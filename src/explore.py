"""First-pass exploration for the 10Alytics 2026 Health Track (Team Moon).

Run from the project root:  python src/explore.py
Outputs: outputs/findings_exploration.md, outputs/figures/*.png

Aggregation convention (used everywhere unless stated):
  region values -> country mean (each region equal weight within a country)
  country means -> group mean (each country equal weight within a group)
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "outputs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
FOOTER = "Synthetic data: simulated for the 10Alytics training challenge, not real-world evidence."
PHASES = ["Pre-Pandemic", "Acute Pandemic", "Recovery", "Post-Pandemic"]
lines: list[str] = []


def out(s: str = "") -> None:
    print(s)
    lines.append(s)


def save(fig, name: str) -> None:
    fig.text(0.01, 0.005, FOOTER, fontsize=7, color="grey", ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(FIG / name, dpi=150)
    plt.close(fig)


def table(df: pd.DataFrame | pd.Series, fmt: str = "{:.2f}") -> None:
    if isinstance(df, pd.Series):
        df = df.to_frame()
    try:
        out(df.to_markdown(floatfmt=fmt.strip("{:}")))
    except ImportError:  # tabulate not installed
        out("```\n" + df.to_string(float_format=lambda x: fmt.format(x)) + "\n```")
    out()


# ---------------------------------------------------------------- 1. load + validate
DATA = ROOT / "10alytics_resources"
read = lambda f: pd.read_csv(DATA / f, encoding="utf-8-sig")
country = read("country.csv")
date = read("date.csv")
system = read("health_system.csv")
perf = read("fact_health_performance.csv")
wf = read("workforce.csv")

out("# First-pass exploration: findings\n")
out(f"_{FOOTER}_\n")
out("## 1. Data quality checks\n")
expected = {"country": (country, 32, "country_id"), "date": (date, 28, "date_id"),
            "health_system": (system, 212, "system_id"), "health_performance": (perf, 5936, "perf_id"),
            "workforce": (wf, 1484, "workforce_id")}
for name, (df, n, pk) in expected.items():
    out(f"- {name}: {len(df)} rows (expected {n}) | PK unique: {df[pk].is_unique} | "
        f"nulls: {int(df.isna().sum().sum())}")
for name, df in [("health_performance", perf), ("workforce", wf)]:
    orphans = {
        "system_id": (~df.system_id.isin(system.system_id)).sum(),
        "country_id": (~df.country_id.isin(country.country_id)).sum(),
        "date_id": (~df.date_id.isin(date.date_id)).sum(),
    }
    mism = (df.merge(system[["system_id", "country_id"]], on="system_id", suffixes=("", "_sys"))
              .eval("country_id != country_id_sys").sum())
    out(f"- {name} orphan keys: {orphans} | fact country != region country: {mism}")
dup = perf.duplicated(["system_id", "date_id"]).sum()
out(f"- health_performance duplicate region-quarter rows: {dup}")
out(f"- workforce date_id always Q4: {wf.merge(date, on='date_id').eval('quarter == 4').all()}")
out()
out("Value ranges (health_performance):\n")
table(perf.drop(columns=["perf_id", "system_id", "country_id", "date_id"]).describe().T[["min", "mean", "max"]])
out("Value ranges (workforce):\n")
table(wf.drop(columns=["workforce_id", "system_id", "country_id", "date_id", "survey_year"]).describe().T[["min", "mean", "max"]])

# ---------------------------------------------------------------- 2. joins
cty = country[["country_id", "country_name", "iso3", "who_region", "income_group", "is_eu_member", "is_oecd_member"]]
p = perf.merge(date[["date_id", "year", "quarter", "year_quarter", "pandemic_phase"]], on="date_id").merge(cty, on="country_id")
w = wf.merge(cty, on="country_id")
p["pandemic_phase"] = pd.Categorical(p.pandemic_phase, PHASES, ordered=True)


def country_then_group(df, metric, by, group=None):
    """Mean of region values per country (+by), then mean of countries per group (+by)."""
    keys = ["country_id"] + by + ([group] if group else [])
    c = df.groupby(keys, observed=True)[metric].mean().reset_index()
    return c.groupby(by + ([group] if group else []), observed=True)[metric].mean()


def uk_vs_eu(df, metric, by="year"):
    c = df.groupby(["country_name", "is_eu_member", by], observed=True)[metric].mean().reset_index()
    uk = c[c.country_name == "United Kingdom"].set_index(by)[metric].rename("UK")
    eu = c[c.is_eu_member].groupby(by)[metric].mean().rename("EU average (10)")
    r = pd.concat([uk, eu], axis=1)
    r["UK minus EU"] = r.UK - r["EU average (10)"]
    return r


# ---------------------------------------------------------------- 3. analysis areas
out("## 2. Pandemic shock in acute care\n")
icu = p.groupby(["country_name", "pandemic_phase"], observed=True).icu_occupancy_pct.mean().unstack()
icu["change_pp"] = icu["Acute Pandemic"] - icu["Pre-Pandemic"]
icu = icu.sort_values("change_pp", ascending=False)
out(f"ICU occupancy, Pre-Pandemic -> Acute (all countries, equal weight): "
    f"{icu['Pre-Pandemic'].mean():.1f}% -> {icu['Acute Pandemic'].mean():.1f}% "
    f"(+{icu.change_pp.mean():.1f} pp; range {icu.change_pp.min():.1f} to {icu.change_pp.max():.1f} pp)\n")
out("Largest and smallest ICU rises (pp):\n")
table(pd.concat([icu.change_pp.head(5), icu.change_pp.tail(5)]), "{:.1f}")
fig, ax = plt.subplots(figsize=(9, 8))
icu.change_pp.sort_values().plot.barh(ax=ax, color="#4C72B0")
ax.set_xlabel("Change in mean ICU occupancy, Acute vs Pre-Pandemic (pp)")
ax.set_title("ICU occupancy shock by country")
save(fig, "01_icu_shock_by_country.png")

ed = country_then_group(p, "ed_4hr_pct", ["date_id", "year_quarter"]).reset_index()
trough = ed.loc[ed.ed_4hr_pct.idxmin()]
base_ed = ed[ed.date_id <= 9].ed_4hr_pct.mean()
out(f"ED 4-hour performance trough: {trough.year_quarter} at {trough.ed_4hr_pct:.1f}% "
    f"(Pre-Pandemic mean {base_ed:.1f}%; drop {trough.ed_4hr_pct - base_ed:.1f} pp). "
    f"Latest (2024 Q4): {ed.ed_4hr_pct.iloc[-1]:.1f}%\n")

resp = country_then_group(p, "respiratory_illness_pct", ["date_id", "year_quarter"]).reset_index()
base_resp = resp[resp.date_id <= 9].respiratory_illness_pct.mean()
resp["vs_base"] = resp.respiratory_illness_pct - base_resp
base_noise = resp[resp.date_id <= 8].respiratory_illness_pct.agg(lambda s: s.max() - s.min())  # 2018-19 band
back = resp[(resp.date_id > 10) & (resp.vs_base.abs() <= base_noise)]
out(f"Respiratory illness: Pre-Pandemic mean {base_resp:.2f}%, peak "
    f"{resp.respiratory_illness_pct.max():.2f}% in {resp.loc[resp.respiratory_illness_pct.idxmax(), 'year_quarter']}. "
    f"First quarter back within the 2018-19 quarter-to-quarter range (±{base_noise:.2f} pp) of baseline: "
    f"{back.year_quarter.iloc[0] if len(back) else 'never'}\n")
out("Acute-care metrics by phase (country-equal weights):\n")
table(pd.concat({m: country_then_group(p, m, ["pandemic_phase"])
                 for m in ["icu_occupancy_pct", "ed_4hr_pct", "respiratory_illness_pct"]}, axis=1), "{:.2f}")

fig, axes = plt.subplots(1, 2, figsize=(12, 4))
axes[0].plot(ed.year_quarter, ed.ed_4hr_pct, marker="o"); axes[0].set_title("ED 4-hour % (country mean)")
axes[1].plot(resp.year_quarter, resp.respiratory_illness_pct, marker="o", color="#C44E52"); axes[1].set_title("Respiratory illness % (country mean)")
for a in axes:
    a.set_xticks(range(0, 28, 4)); a.set_xticklabels(ed.year_quarter[::4], rotation=45)
    a.axvspan(9, 14, color="grey", alpha=0.15)
save(fig, "02_ed_and_respiratory_trend.png")

out("## 3. Elective backlog and recovery\n")
ew = p[p.year.isin([2019, 2021])].groupby(["country_name", "year"]).elective_wait_weeks.mean().unstack()
ew["change"] = ew[2021] - ew[2019]
out(f"Elective wait, 2019 -> 2021 (country mean): {ew[2019].mean():.1f} -> {ew[2021].mean():.1f} weeks "
    f"(+{ew.change.mean():.1f}); change median {ew.change.median():.1f}, sd {ew.change.std():.1f}, "
    f"range {ew.change.min():.1f} to {ew.change.max():.1f}\n")
med = ew.change.median()
for tol in (1, 2):
    out(f"- Countries within ±{tol} week(s) of the median change: {(ew.change.sub(med).abs() <= tol).sum()} of 32")
out("\nChange in elective wait 2019->2021 (weeks), sorted:\n")
table(ew.sort_values("change", ascending=False), "{:.1f}")

nord = ["Sweden", "Norway", "Denmark", "Finland", "Germany"]
nq = p[p.country_name.isin(nord) & (p.year >= 2021)].groupby(["year_quarter", "country_name"]).elective_wait_weeks.mean().unstack()
out("Elective wait (weeks) after 2021, Nordics + Germany, every 2nd quarter:\n")
table(nq.iloc[::2], "{:.1f}")
fig, ax = plt.subplots(figsize=(10, 4))
nq.plot(ax=ax, marker="o"); ax.set_ylabel("Weeks"); ax.set_title("Elective waits after 2021: Nordics and Germany")
save(fig, "03_elective_nordics_germany.png")

uk_ew = uk_vs_eu(p, "elective_wait_weeks")
uk19 = uk_ew.loc[2019, "UK"]
uk_ew["UK vs own 2019"] = uk_ew.UK - uk19
out("UK elective wait vs 2019 and EU (weeks):\n")
table(uk_ew, "{:.1f}")
fig, ax = plt.subplots(figsize=(8, 4))
uk_ew[["UK", "EU average (10)"]].plot(ax=ax, marker="o"); ax.axhline(uk19, ls="--", c="grey", label="UK 2019")
ax.set_ylabel("Weeks"); ax.set_title("Elective waits: UK vs EU"); ax.legend()
save(fig, "04_elective_uk_vs_eu.png")

out("## 4. Health spending\n")
sp = uk_vs_eu(p, "health_spend_per_capita_usd")
c_all = p.groupby(["country_name", "is_eu_member"]).health_spend_per_capita_usd.mean().reset_index()
uk_all = c_all.loc[c_all.country_name == "United Kingdom", "health_spend_per_capita_usd"].iloc[0]
eu_all = c_all[c_all.is_eu_member].health_spend_per_capita_usd.mean()
out(f"Whole-period average spend per person: UK ${uk_all:,.0f} vs EU ${eu_all:,.0f} "
    f"(UK {100 * (uk_all / eu_all - 1):+.1f}%). UK rank among 11 (UK + 10 EU): "
    f"{int(c_all[c_all.is_eu_member | (c_all.country_name == 'United Kingdom')].health_spend_per_capita_usd.rank(ascending=False)[c_all.country_name == 'United Kingdom'].iloc[0])}\n")
table(sp, "{:,.0f}")

out("## 5. Workforce under strain\n")
bo = country_then_group(w, "burnout_index", ["survey_year"])
out(f"Burnout index by year (country mean); peak {bo.idxmax()} at {bo.max():.1f}:\n")
table(bo, "{:.1f}")
r_all = w[["vacancy_rate_pct", "burnout_index"]].corr().iloc[0, 1]
r_within = (w.assign(v=w.vacancy_rate_pct - w.groupby("country_id").vacancy_rate_pct.transform("mean"),
                     b=w.burnout_index - w.groupby("country_id").burnout_index.transform("mean"))[["v", "b"]].corr().iloc[0, 1])
slope = (w.vacancy_rate_pct.cov(w.burnout_index) / w.vacancy_rate_pct.var())
out(f"Vacancy vs burnout, all 1,484 region-years: Pearson r = {r_all:.2f}, slope ≈ {slope:.2f} burnout pts per 1 pp vacancy; "
    f"within-country (country-demeaned) r = {r_within:.2f}\n")
fig, ax = plt.subplots(figsize=(7, 5))
for g, d in w.groupby("income_group"):
    ax.scatter(d.vacancy_rate_pct, d.burnout_index, s=8, alpha=0.5, label=g)
ax.set_xlabel("Vacancy rate (%)"); ax.set_ylabel("Burnout index"); ax.set_title(f"Vacancy vs burnout (r = {r_all:.2f})"); ax.legend(fontsize=8)
save(fig, "05_vacancy_vs_burnout.png")

out("UK vs EU vacancy rate (%):\n")
table(uk_vs_eu(w, "vacancy_rate_pct", "survey_year"), "{:.1f}")
hic = w[w.income_group == "High income"]
bc = hic.groupby(["country_name", "survey_year"]).burnout_index.mean().unstack()
bc["change_2022_2024"] = bc[2024] - bc[2022]
out(f"Burnout change 2022->2024: UK {bc.loc['United Kingdom', 'change_2022_2024']:+.1f} vs other high-income countries "
    f"mean {bc.drop('United Kingdom').change_2022_2024.mean():+.1f} "
    f"(range {bc.drop('United Kingdom').change_2022_2024.min():+.1f} to {bc.drop('United Kingdom').change_2022_2024.max():+.1f})\n")

out("## 6. Long-running disease trends\n")
for metric in ["cardiovascular_prevalence_pct", "diabetes_prevalence_pct"]:
    t = country_then_group(p, metric, ["year"], "who_region").unstack("who_region")
    out(f"{metric} by WHO region (2018 vs 2024, change):\n")
    table(pd.DataFrame({"2018": t.loc[2018], "2024": t.loc[2024], "change": t.loc[2024] - t.loc[2018]}), "{:.2f}")
ca = country_then_group(p, "cancer_incidence_per_100k", ["year"], "income_group").unstack(1)
out("Cancer incidence per 100k by income group:\n")
table(ca, "{:.1f}")
out(f"Change 2018->2024: High income {ca.loc[2024, 'High income'] - ca.loc[2018, 'High income']:+.1f}, "
    f"Low income {ca.loc[2024, 'Low income'] - ca.loc[2018, 'Low income']:+.1f}. "
    f"Ratio HIC/LIC 2024: {ca.loc[2024, 'High income'] / ca.loc[2024, 'Low income']:.1f}x "
    "(recorded incidence reflects diagnostic capacity and older populations, not only true risk)\n")
fig, axes = plt.subplots(1, 3, figsize=(15, 4))
for a, metric, title in [(axes[0], "cardiovascular_prevalence_pct", "CVD prevalence %"),
                         (axes[1], "diabetes_prevalence_pct", "Diabetes prevalence %")]:
    country_then_group(p, metric, ["year"], "who_region").unstack(1).plot(ax=a, marker="o", legend=a is axes[0]); a.set_title(title)
axes[0].legend(fontsize=6)
ca.plot(ax=axes[2], marker="o"); axes[2].set_title("Cancer incidence /100k by income"); axes[2].legend(fontsize=6)
save(fig, "06_disease_trends.png")

out("## 7. Seed for waste lens: length of stay and readmissions\n")
ry = p.groupby(["system_id", "country_name", "income_group"])[["avg_length_of_stay_days", "readmission_30d_pct", "beds_per_1000"]].mean().reset_index()
out("Region-level spread (whole period means):\n")
table(ry[["avg_length_of_stay_days", "readmission_30d_pct", "beds_per_1000"]].describe().T[["min", "25%", "50%", "75%", "max"]], "{:.2f}")
los_c = p.groupby(["country_name", "income_group"]).avg_length_of_stay_days.mean().reset_index()
los_c["peer_best"] = los_c.groupby("income_group").avg_length_of_stay_days.transform(lambda s: s.quantile(0.25))
los_c["excess_days_vs_peer_q1"] = (los_c.avg_length_of_stay_days - los_c.peer_best).clip(lower=0)
out("Countries with the most excess LOS vs best-quartile peers in the same income group (days per stay):\n")
table(los_c.sort_values("excess_days_vs_peer_q1", ascending=False).head(8).set_index("country_name")[["income_group", "avg_length_of_stay_days", "peer_best", "excess_days_vs_peer_q1"]], "{:.2f}")
yl = pd.concat({m: country_then_group(p, m, ["pandemic_phase"])
                for m in ["avg_length_of_stay_days", "readmission_30d_pct"]}, axis=1)
out("LOS and readmission by phase:\n")
table(yl, "{:.2f}")

(ROOT / "outputs" / "findings_exploration.md").write_text("\n".join(lines), encoding="utf-8")
print(f"\nSaved findings and figures to {ROOT / 'outputs'}")
