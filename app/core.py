"""Shared data, models and engines for the Health Capacity Navigator app.

Everything here is cached. Analysis outputs come from `python src/models.py`
(outputs/powerbi/*.csv); the resource engine and forecasts are computed here.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "10alytics_resources"
PBI = ROOT / "outputs" / "powerbi"
FIGS = ROOT / "outputs" / "figures"
APP_NAME = "Health Capacity Navigator"
FOOTER = "Synthetic data: simulated for the 10Alytics training challenge, not real-world evidence."
SIM_NOTE = ("Supply inventory is SIMULATED to demonstrate how the platform works once connected to real stock "
            "systems. Capacity, workforce and performance figures come from the challenge dataset.")
PHASES = ["Pre-Pandemic", "Acute Pandemic", "Recovery", "Post-Pandemic"]
NORDIC_DEU = ["Sweden", "Norway", "Denmark", "Finland", "Germany"]
BANDS = [("Critical", 70), ("High", 50), ("Medium", 30), ("Low", 0)]
BAND_COLOURS = {"Critical": "#C0392B", "High": "#E67E22", "Medium": "#F1C40F", "Low": "#7F8C8D"}
METRICS = {
    "csi": ("Capacity Strain Index", "z", +1),
    "icu_occupancy_pct": ("ICU occupancy", "%", +1),
    "ed_4hr_pct": ("ED seen within 4 hours", "%", -1),
    "elective_wait_weeks": ("Elective wait", "weeks", +1),
    "readmission_30d_pct": ("30-day readmission", "%", +1),
    "avg_length_of_stay_days": ("Average length of stay", "days", +1),
}


# ------------------------------------------------------------------ page chrome
def page_setup(title: str, icon: str = "🏥") -> str:
    st.set_page_config(page_title=f"{title} · {APP_NAME}", page_icon=icon, layout="wide")
    data_guard()
    cdf = load_raw()["country"]
    countries = sorted(cdf.country_name)
    name_to_iso = dict(zip(cdf.country_name, cdf.iso3))
    lookup = {k.lower(): n for n, i in name_to_iso.items() for k in (n, i)}   # accepts "KEN", "ken", "Kenya"
    # Streamlit deletes a widget's state when you navigate to a page that hasn't drawn it yet, so the
    # choice lives in a plain session key ("focus_country") and the widget key ("_focus_widget") just mirrors it.
    # A new session (browser refresh, shared link) starts from ?country=<ISO3 or name> in the URL.
    if "focus_country" not in st.session_state:
        requested = st.query_params.get("country")
        st.session_state.focus_country = lookup.get(str(requested).strip().lower(), "United Kingdom") if requested else "United Kingdom"
        if requested and str(requested).strip().lower() not in lookup:
            st.toast(f"Unknown country '{requested}' in link; showing United Kingdom.", icon="⚠️")

    def _remember_focus():
        st.session_state.focus_country = st.session_state._focus_widget
        st.query_params["country"] = name_to_iso[st.session_state.focus_country]

    with st.sidebar:
        st.markdown(f"### {APP_NAME}")
        st.selectbox("Focus country", countries, index=countries.index(st.session_state.focus_country),
                     key="_focus_widget", on_change=_remember_focus,
                     help="Applies across all pages and stays fixed as you move between them.")
        st.caption(FOOTER)
    # keep the URL in sync on every page (page navigation clears query params)
    iso = name_to_iso[st.session_state.focus_country]
    if st.query_params.get("country") != iso:
        st.query_params["country"] = iso
    return st.session_state.focus_country


def footer(simulated: bool = False) -> None:
    st.divider()
    st.caption(FOOTER + (" " + SIM_NOTE if simulated else ""))


def band(score: float) -> str:
    return next(name for name, cut in BANDS if score >= cut)


def data_guard() -> None:
    needed = ["region_scores.csv", "country_scores.csv", "csi_region_quarter.csv",
              "drivers_elective_wait_weeks.csv", "drivers_avg_length_of_stay_days.csv"]
    missing = [f for f in needed if not (PBI / f).exists()]
    if missing:
        st.error(f"Model outputs missing: {missing}. Run `python src/models.py` from the project root first.")
        st.stop()


# ------------------------------------------------------------------ data
@st.cache_data
def load_raw() -> dict[str, pd.DataFrame]:
    read = lambda f: pd.read_csv(DATA / f, encoding="utf-8-sig")
    return {"country": read("country.csv"), "date": read("date.csv"), "system": read("health_system.csv"),
            "perf": read("fact_health_performance.csv"), "workforce": read("workforce.csv")}


@st.cache_data
def load_scores() -> dict[str, pd.DataFrame]:
    raw = load_raw()
    region = pd.read_csv(PBI / "region_scores.csv").merge(
        raw["system"][["system_id", "system_code", "system_name", "country_id", "area_type", "population_thousands"]],
        on="system_id").merge(raw["country"][["country_id", "country_name", "iso3", "income_group", "is_eu_member"]],
                              on="country_id")
    country = pd.read_csv(PBI / "country_scores.csv").merge(raw["country"][["country_id", "iso3", "who_region"]],
                                                            on="country_id")
    elec = region.groupby("country_name").elective_wait_weeks_recovery_pct.mean().rename("elective_recovery_pct")
    country = country.merge(elec, on="country_name")
    drivers = {t: pd.read_csv(PBI / f"drivers_{t}.csv", index_col=0)
               for t in ["elective_wait_weeks", "avg_length_of_stay_days"]}
    return {"region": region, "country": country, "drivers": drivers}


@st.cache_data
def perf_full() -> pd.DataFrame:
    raw = load_raw()
    csi = pd.read_csv(PBI / "csi_region_quarter.csv")[["perf_id", "csi"]]
    p = (raw["perf"].merge(csi, on="perf_id")
         .merge(raw["date"][["date_id", "year", "quarter", "year_quarter", "pandemic_phase"]], on="date_id")
         .merge(raw["country"][["country_id", "country_name", "iso3", "income_group", "is_eu_member", "who_region"]],
                on="country_id")
         .merge(raw["system"][["system_id", "system_code", "population_thousands"]], on="system_id"))
    return p


@st.cache_data
def workforce_full() -> pd.DataFrame:
    raw = load_raw()
    return (raw["workforce"].merge(raw["country"][["country_id", "country_name", "income_group", "is_eu_member"]],
                                   on="country_id")
            .merge(raw["system"][["system_id", "system_code", "population_thousands"]], on="system_id"))


def country_series(metric: str) -> pd.DataFrame:
    """Country-level quarterly series (mean of regions)."""
    p = perf_full()
    return p.groupby(["country_name", "date_id", "year_quarter"], as_index=False)[metric].mean()


# ------------------------------------------------------------------ forecasting
FUTURE_Q = ["2025 Q1", "2025 Q2", "2025 Q3", "2025 Q4"]


def trend_forecast(y: np.ndarray, horizon: int = 4, window: int = 8, z: float = 1.28):
    """Linear trend on the last `window` quarters; returns (forecast, lower, upper) with an ~80% band."""
    y = np.asarray(y, float)[-window:]
    x = np.arange(len(y))
    slope, intercept = np.polyfit(x, y, 1)
    resid_sd = np.std(y - (slope * x + intercept), ddof=2) if len(y) > 2 else 0.0
    fx = np.arange(len(y), len(y) + horizon)
    f = slope * fx + intercept
    width = z * resid_sd * np.sqrt(1 + 1 / len(y) + (fx - x.mean()) ** 2 / ((x - x.mean()) ** 2).sum())
    return f, f - width, f + width


@st.cache_data
def region_forecasts(metric: str) -> pd.DataFrame:
    """4-quarter trend projection per region for one metric (Post-Pandemic window)."""
    p = perf_full().sort_values("date_id")
    rows = []
    for sid, g in p.groupby("system_id"):
        f, lo, hi = trend_forecast(g[metric].to_numpy())
        rows += [{"system_id": sid, "year_quarter": q, "forecast": a, "lower": b, "upper": c}
                 for q, a, b, c in zip(FUTURE_Q, f, lo, hi)]
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ simulated supply catalogue
# (item, criticality, units used per occupied bed-day, lead time days, shelf life days)
SUPPLY_CATALOGUE = [
    ("Medical oxygen (cylinder-equivalents)", "Critical", 0.15, 7, 1095),
    ("IV fluids (1 L bags)", "Critical", 1.20, 14, 730),
    ("Broad-spectrum antibiotics (courses)", "Critical", 0.08, 21, 540),
    ("Blood products (units)", "Critical", 0.03, 3, 42),
    ("Insulin (vials)", "Important", 0.05, 30, 730),
    ("Surgical / procedure kits", "Important", 0.10, 30, 1095),
    ("Nitrile gloves (boxes of 100)", "Routine", 0.60, 21, 1825),
    ("Syringes and needles (packs of 100)", "Routine", 0.20, 21, 1825),
]
CRIT_WEIGHT = {"Critical": 1.0, "Important": 0.75, "Routine": 0.5}
SAFETY_DAYS, REVIEW_DAYS, OVERSTOCK_DAYS = 7, 30, 120


@st.cache_data
def supply_status(surge_pct: int = 0) -> pd.DataFrame:
    """Simulated stock position per region and item, with shortage / expiry / overstock flags."""
    reg = load_scores()["region"]
    rows = []
    for _, r in reg.iterrows():
        daily_bed_days = r.occupied_bed_days / 365 * (1 + surge_pct / 100)
        for i, (item, crit, rate, lead, shelf) in enumerate(SUPPLY_CATALOGUE):
            rng = np.random.default_rng(int(r.system_id) * 100 + i)
            usage = max(daily_bed_days * rate, 0.01)
            base_usage = r.occupied_bed_days / 365 * rate
            cover_at_base = float(np.clip(rng.lognormal(np.log(40), 0.6), 2, 365))
            if shelf < 60:                       # perishables are held on short cycles
                cover_at_base = float(np.clip(rng.lognormal(np.log(12), 0.5), 1, 60))
            stock = base_usage * cover_at_base
            remaining_shelf = shelf * rng.uniform(0.15, 1.0)   # oldest batch's remaining life
            cover = stock / usage
            waste_units = max(0.0, stock - usage * remaining_shelf)
            reorder = max(0.0, (lead + SAFETY_DAYS + REVIEW_DAYS) * usage - stock)
            at_risk_cut = lead * 1.5 + SAFETY_DAYS
            if cover < lead:
                status, sev = "Shortage", float(np.clip(1 - cover / at_risk_cut, 0.6, 1))
            elif cover < at_risk_cut:
                status, sev = "At risk", float(np.clip(1 - cover / at_risk_cut, 0.2, 0.6))
            elif waste_units > 0.05 * stock:
                status, sev = "Expiry risk", float(np.clip(waste_units / stock, 0, 1)) * 0.6
            elif cover > OVERSTOCK_DAYS:
                status, sev = "Overstock", float(np.clip((cover - OVERSTOCK_DAYS) / 240, 0, 1)) * 0.4
            else:
                status, sev = "OK", 0.0
            action = {"Shortage": f"Emergency order {reorder:,.0f} units; lead time {lead} d exceeds cover",
                      "At risk": f"Reorder {reorder:,.0f} units now",
                      "Expiry risk": f"Redistribute ~{waste_units:,.0f} units to higher-use regions before expiry",
                      "Overstock": "Pause procurement; draw down stock",
                      "OK": "No action"}[status]
            rows.append({"system_id": r.system_id, "system_code": r.system_code, "country_name": r.country_name,
                         "item": item, "criticality": crit, "daily_usage": usage, "stock_units": stock,
                         "days_of_cover": cover, "lead_time_days": lead, "reorder_units": reorder,
                         "expiry_waste_units": waste_units, "status": status,
                         "priority": round(100 * sev * CRIT_WEIGHT[crit]), "action": action})
    df = pd.DataFrame(rows)
    df["band"] = df.priority.map(band)
    return df


# ------------------------------------------------------------------ capacity & workforce needs
@st.cache_data
def capacity_needs() -> pd.DataFrame:
    """Data-driven needs per region: ICU pressure, elective backlog, staffing gaps, workforce strain, bed-day release."""
    p, w, reg = perf_full(), workforce_full(), load_scores()["region"]
    latest = p[p.year == 2024].groupby("system_id")[["elective_wait_weeks", "ed_4hr_pct", "icu_occupancy_pct"]].mean()
    base = p[p.pandemic_phase == "Pre-Pandemic"].groupby("system_id").elective_wait_weeks.mean().rename("wait_base")
    icu_f = region_forecasts("icu_occupancy_pct").groupby("system_id").forecast.max().rename("icu_forecast_max")
    w24 = w[w.survey_year == 2024].set_index("system_id")
    for c in ["doctors_per_1000", "nurses_per_1000", "vacancy_rate_pct"]:
        w24[f"{c}_peer"] = w24.groupby("income_group")[c].transform("median")
    df = reg.set_index("system_id").join(latest).join(base).join(icu_f).join(
        w24[["doctors_per_1000", "nurses_per_1000", "vacancy_rate_pct", "burnout_index",
             "doctors_per_1000_peer", "nurses_per_1000_peer", "vacancy_rate_pct_peer"]])
    rows = []
    for sid, r in df.iterrows():
        common = {"system_id": sid, "system_code": r.system_code, "country_name": r.country_name}
        # ICU
        sev = float(np.clip((r.icu_forecast_max - 80) / 15, 0, 1))
        rows.append(common | {"resource": "ICU capacity", "category": "Capacity",
                              "status": "Shortage" if r.icu_forecast_max >= 90 else "At risk" if r.icu_forecast_max >= 85 else "OK",
                              "gap": f"Peak forecast occupancy {r.icu_forecast_max:.1f}% (target <= 85%)",
                              "priority": round(100 * sev),
                              "action": "Open surge ICU beds / step-down pathway" if sev > 0.33 else "Monitor"})
        # elective backlog
        gap_w = r.elective_wait_weeks - r.wait_base
        sev = float(np.clip(gap_w / r.wait_base, 0, 1))
        rows.append(common | {"resource": "Elective capacity", "category": "Capacity",
                              "status": "Shortage" if sev >= 0.5 else "At risk" if sev >= 0.15 else "OK",
                              "gap": f"Wait {r.elective_wait_weeks:.1f} wk vs {r.wait_base:.1f} wk pre-pandemic (+{gap_w:.1f})",
                              "priority": round(100 * sev * 0.9),
                              "action": "Ring-fence elective beds; release bed-days via LOS reduction" if sev >= 0.15 else "Monitor"})
        # staffing
        for c, label in [("doctors_per_1000", "Doctors"), ("nurses_per_1000", "Nurses")]:
            gap = r[f"{c}_peer"] - r[c]
            fte = gap * r.population_thousands
            gp = gap / r[f"{c}_peer"]
            sev = float(np.clip(gp / 0.4, 0, 1))
            rows.append(common | {"resource": label, "category": "Workforce",
                                  "status": "Shortage" if gp >= 0.2 else "At risk" if gp >= 0.05 else "OK",
                                  "gap": (f"{r[c]:.2f} per 1,000 vs peer median {r[f'{c}_peer']:.2f} "
                                          f"(~{fte:,.0f} FTE short)") if gap > 0 else f"{r[c]:.2f} per 1,000, at or above peer median",
                                  "priority": round(100 * sev * 0.85),
                                  "action": f"Recruit / retain ~{fte:,.0f} {label.lower()}" if gp >= 0.05 else "Maintain"})
        # workforce strain
        sev = float(np.clip((r.vacancy_rate_pct - r.vacancy_rate_pct_peer) / 8, 0, 1) * 0.5
                    + np.clip((r.burnout_index - 60) / 25, 0, 1) * 0.5)
        rows.append(common | {"resource": "Workforce wellbeing", "category": "Workforce",
                              "status": "Shortage" if sev >= 0.6 else "At risk" if sev >= 0.3 else "OK",
                              "gap": f"Vacancy {r.vacancy_rate_pct:.1f}% (peer {r.vacancy_rate_pct_peer:.1f}%), burnout {r.burnout_index:.1f}",
                              "priority": round(100 * sev * 0.8),
                              "action": "Retention package, rota relief, wellbeing support" if sev >= 0.3 else "Maintain"})
        # efficiency opportunity
        share = r.releasable_bed_days / r.occupied_bed_days if r.occupied_bed_days else 0
        rows.append(common | {"resource": "Bed-days (LOS / readmissions)", "category": "Efficiency",
                              "status": "Opportunity" if share > 0.02 else "OK",
                              "gap": f"{r.releasable_bed_days:,.0f} bed-days/yr releasable ({100 * share:.1f}%), "
                                     f"~{r.extra_patients:,.0f} extra patients",
                              "priority": round(100 * float(np.clip(share / 0.3, 0, 1)) * 0.6),
                              "action": "Discharge-planning and readmission-prevention programme" if share > 0.02 else "Maintain"})
    df = pd.DataFrame(rows)
    df["band"] = df.priority.map(band)
    return df


def all_needs(surge_pct: int = 0) -> pd.DataFrame:
    s = supply_status(surge_pct)
    sup = s.assign(resource=s["item"], category="Supplies",
                   gap=s.apply(lambda r: f"{r.days_of_cover:.0f} days cover vs {r.lead_time_days} d lead time", axis=1))
    cols = ["system_id", "system_code", "country_name", "category", "resource", "status", "gap", "priority", "band", "action"]
    return pd.concat([capacity_needs()[cols], sup[cols]], ignore_index=True).sort_values("priority", ascending=False)


# ------------------------------------------------------------------ headline findings (computed live)
@st.cache_data
def headline_findings() -> list[tuple[str, str]]:
    p, w, sc = perf_full(), workforce_full(), load_scores()
    c = sc["country"].set_index("country_name")
    phase = p.groupby(["country_id", "pandemic_phase"]).csi.mean().groupby("pandemic_phase").mean()
    cls = c.recovery_class.value_counts()
    uk_rec = c.loc["United Kingdom", "elective_recovery_pct"]
    nd = c.loc[NORDIC_DEU, "elective_recovery_pct"]
    others = c.drop(["United Kingdom"] + NORDIC_DEU).elective_recovery_pct
    yr = p.groupby(["country_name", "is_eu_member", "year"]).elective_wait_weeks.mean().reset_index()
    uk24 = yr[(yr.country_name == "United Kingdom") & (yr.year == 2024)].elective_wait_weeks.iloc[0]
    eu24 = yr[yr.is_eu_member & (yr.year == 2024)].elective_wait_weeks.mean()
    v = w[w.survey_year == 2024].groupby(["country_name", "is_eu_member"]).vacancy_rate_pct.mean().reset_index()
    uk_v, eu_v = v[v.country_name == "United Kingdom"].vacancy_rate_pct.iloc[0], v[v.is_eu_member].vacancy_rate_pct.mean()
    staff = sc["region"].groupby("country_name").staff_per_1000.mean()
    rho = spearmanr(staff.reindex(c.index), c.elective_recovery_pct).statistic
    ltc = ["Japan", "South Korea", "China"]
    ex = c.drop(ltc)
    rel_pct = 100 * ex.releasable_bed_days_m.sum() / ex.occupied_bed_days_m.sum()
    ed = p.groupby(["country_id", "year_quarter"]).ed_4hr_pct.mean().groupby("year_quarter").mean()
    return [
        ("Strain peaked after the acute phase and has not returned to baseline",
         f"Capacity Strain Index (all countries): Pre-Pandemic {phase['Pre-Pandemic']:+.2f}, Acute {phase['Acute Pandemic']:+.2f}, "
         f"Recovery {phase['Recovery']:+.2f}, Post-Pandemic {phase['Post-Pandemic']:+.2f}. ED 4-hour performance bottomed at "
         f"{ed.min():.1f}% in {ed.idxmin()} and no region has recovered 90% of its ED shock."),
        ("The UK is the only country classed as Not recovered on elective waits",
         f"By 2024, {cls['Recovered']} countries were Recovered (at least 90% of the elective-wait shock reversed), "
         f"{cls['Partial']} Partial (50-90%) and {cls['Not recovered']} Not recovered (under 50%). "
         f"Share of the shock recovered: UK {uk_rec:.0f}%, Nordics + Germany {nd.min():.0f}-{nd.max():.0f}%, "
         f"all other countries {others.min():.0f}-{others.max():.0f}%. UK waits are {uk24:.1f} weeks vs an EU average of {eu24:.1f}."),
        ("Workforce capacity separates the systems that recovered",
         f"Countries with more doctors + nurses per 1,000 recovered more of their backlog (Spearman rho = {rho:.2f}, n = 32). "
         f"UK vacancy rate 2024: {uk_v:.1f}% vs EU {eu_v:.1f}%. Association, not proven cause."),
        ("Length of stay and readmissions lock up capacity, supplies and waste",
         f"Bringing above-median regions to their income-group median would release {rel_pct:.1f}% of occupied bed-days "
         f"({ex.releasable_bed_days_m.sum():.0f}M per year, excluding Japan, South Korea and China, whose long stays partly "
         f"reflect long-term care) - room for ~{ex.extra_patients_k.sum() / 1e3:.0f}M more patients without new beds."),
    ]


HEADLINE_RECOMMENDATION = ("Grow capacity by using existing beds better, not by building more: cut avoidable length of stay "
                           "and readmissions to release bed-days, protect a workforce-led elective recovery plan, and "
                           "manage supplies on days-of-cover against lead time so shortages and expiry waste are caught early.")
