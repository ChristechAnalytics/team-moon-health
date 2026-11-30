import datetime as dt
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import streamlit as st
from fpdf import FPDF
from PIL import Image

import core

focus = core.page_setup("Board Report", "📄")
st.title("📄 Board Report")
st.markdown("Generate a PDF report built from the live analysis: executive summary, findings with the numbers behind "
            "them, charts, a priority action list for the focus country, method notes and caveats.")

ALL_LABEL = "All countries (submission edition)"
scope = st.radio("Report scope", [ALL_LABEL, f"Focus country: {focus}"], horizontal=True,
                 help="All countries: the cross-system analytical report for the board, with the UK as the case study. "
                      "Focus country: the same analysis written for the country chosen in the sidebar, plus its "
                      "priority action list.")
all_scope = scope == ALL_LABEL
include_priorities, n_actions, surge = False, 15, 0
if all_scope:
    st.caption("Covers all 32 countries. The simulated supply figures and the priority action list are left out because "
               "they rely on demo data; the supply method is described in one labelled paragraph.")
else:
    c1, c2 = st.columns(2)
    include_priorities = c1.checkbox(f"Include {focus} priority action list", value=True)
    n_actions = c2.slider("Number of priority actions", 5, 30, 15)
    surge = st.slider("Demand scenario for supply section (bed-day surge %)", 0, 50, 0, 5)

UNI = str.maketrans({"–": "-", "—": "-", "≥": ">=", "≤": "<=", "’": "'", "‘": "'", "“": '"', "”": '"', "×": "x",
                     "→": "->", "…": "...", "•": "-", "±": "+/-", "₂": "2"})


def t(s: str) -> str:
    return str(s).translate(UNI).encode("latin-1", "replace").decode("latin-1")


class Report(FPDF):
    def multi_cell(self, *args, **kwargs):  # default: return to the left margin on the next line
        kwargs.setdefault("new_x", "LMARGIN")
        kwargs.setdefault("new_y", "NEXT")
        return super().multi_cell(*args, **kwargs)

    def header(self):
        if self.page_no() > 1:
            self.set_font("Helvetica", "I", 8); self.set_text_color(120)
            self.cell(0, 6, t(f"{core.APP_NAME} - Board report"), align="R"); self.ln(8); self.set_text_color(0)

    def footer(self):
        self.set_y(-12); self.set_font("Helvetica", "I", 7); self.set_text_color(120)
        self.cell(0, 5, t(core.FOOTER + f"   Page {self.page_no()}"), align="C"); self.set_text_color(0)

    def h1(self, s):
        self.set_font("Helvetica", "B", 15); self.set_text_color(20, 60, 110); self.multi_cell(0, 8, t(s)); self.ln(1)
        self.set_text_color(0)

    def h2(self, s):
        self.set_font("Helvetica", "B", 11.5); self.multi_cell(0, 6.5, t(s)); self.ln(0.5)

    def para(self, s, size=9.5):
        self.set_font("Helvetica", "", size); self.multi_cell(0, 5, t(s)); self.ln(1.5)

    def figure(self, path, caption, w=180):
        if not path.exists():
            return
        with Image.open(path) as im:
            h = w * im.height / im.width
        if self.get_y() + h + 10 > self.h - 16:
            self.add_page()
        self.image(str(path), w=w, x=(210 - w) / 2); self.set_font("Helvetica", "I", 8)
        self.multi_cell(0, 4.5, t(caption)); self.ln(2)


def priority_chart(df) -> bytes:
    d = df.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.barh([f"{a} | {b}" for a, b in zip(d.system_code, d.resource)], d.priority,
            color=[core.BAND_COLOURS[b] for b in d.band])
    ax.set_xlim(0, 100); ax.set_xlabel("Priority score (0-100)"); ax.tick_params(axis="y", labelsize=7)
    ax.set_title(f"Top priority needs: {focus}")
    fig.text(0.01, 0.005, core.FOOTER, fontsize=6, color="grey")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=150); plt.close(fig)
    return buf.getvalue()


def group_mean(df, metric, by, years):
    """Region -> country mean -> equal-weight group mean (the convention used throughout)."""
    d = df[df.year.isin(years)]
    cm = d.groupby(["country_name", by, "year"])[metric].mean().reset_index()
    return cm.groupby([by, "year"])[metric].mean().unstack()


def uk_eu(df, metric, by):
    """UK value and equal-weight mean of the EU member countries."""
    cm = df.groupby(["country_name", "is_eu_member"] + by)[metric].mean().reset_index()
    uk, eu = cm[cm.country_name == "United Kingdom"], cm[cm.is_eu_member]
    if not by:
        return uk[metric].iloc[0], eu[metric].mean()
    return uk.set_index(by)[metric], eu.groupby(by)[metric].mean()


def brief_numbers() -> dict:
    """Numbers the brief asks for that are not in the model outputs. Same definitions as src/explore.py."""
    p, w = core.perf_full(), core.workforce_full()
    n = {}
    # respiratory illness: first quarter back within the 2018-19 quarter-to-quarter range of the pre-pandemic mean
    q = (p.groupby(["country_name", "date_id", "year_quarter", "year", "pandemic_phase"]).respiratory_illness_pct.mean()
         .groupby(["date_id", "year_quarter", "year", "pandemic_phase"]).mean().reset_index().sort_values("date_id"))
    v = q.respiratory_illness_pct
    n["resp_base"] = v[q.pandemic_phase == "Pre-Pandemic"].mean()
    n["resp_band"] = v[q.year <= 2019].max() - v[q.year <= 2019].min()
    n["resp_peak"], n["resp_peak_q"] = v.max(), q.loc[v.idxmax(), "year_quarter"]
    back = q[(q.date_id > 10) & ((v - n["resp_base"]).abs() <= n["resp_band"])]
    n["resp_back"] = back.year_quarter.iloc[0] if len(back) else None
    # elective waits, 2019 vs 2021
    ew = p[p.year.isin([2019, 2021])].groupby(["country_name", "year"]).elective_wait_weeks.mean().unstack()
    ch = ew[2021] - ew[2019]
    n["ew"] = (ew[2019].mean(), ew[2021].mean(), ch.median(), ch.min(), ch.max())
    n["ew_rose"] = int((ch > 0).sum())
    n["ew_1wk"], n["ew_2wk"] = (int(((ch - ch.median()).abs() <= k).sum()) for k in (1, 2))
    n["uk_wait"], n["eu_wait"] = uk_eu(p, "elective_wait_weeks", ["year"])
    # spending
    n["uk_spend_all"], n["eu_spend_all"] = uk_eu(p, "health_spend_per_capita_usd", [])
    n["uk_spend"], n["eu_spend"] = uk_eu(p, "health_spend_per_capita_usd", ["year"])
    cs = p[p.is_eu_member | (p.country_name == "United Kingdom")].groupby("country_name").health_spend_per_capita_usd.mean()
    n["spend_rank"], n["spend_n"] = int(cs.rank(ascending=False)["United Kingdom"]), len(cs)
    # workforce
    n["burnout"] = (w.groupby(["country_name", "survey_year"]).burnout_index.mean().groupby("survey_year").mean())
    n["uk_vac"], n["eu_vac"] = uk_eu(w, "vacancy_rate_pct", ["survey_year"])
    n["r"] = w.vacancy_rate_pct.corr(w.burnout_index)
    n["slope"] = w.vacancy_rate_pct.cov(w.burnout_index) / w.vacancy_rate_pct.var()
    dm = w[["vacancy_rate_pct", "burnout_index"]] - w.groupby("country_id")[["vacancy_rate_pct", "burnout_index"]].transform("mean")
    n["r_within"] = dm.vacancy_rate_pct.corr(dm.burnout_index)
    b = (w[w.income_group == "High income"].groupby(["country_name", "survey_year"]).burnout_index.mean().unstack())
    fall = b[2024] - b[2022]
    n["uk_fall"], n["hic_fall"] = fall["United Kingdom"], fall.drop("United Kingdom")
    return n


def all_countries_sections(pdf, c):
    p = core.perf_full()
    n = brief_numbers()
    phase = p.groupby(["country_id", "pandemic_phase"]).csi.mean().groupby("pandemic_phase").mean()
    icu = p.groupby(["country_id", "pandemic_phase"]).icu_occupancy_pct.mean().groupby("pandemic_phase").mean()
    most, least = c.sort_values("post_rank"), c.sort_values("post_rank", ascending=False)

    pdf.add_page(); pdf.h1("1. Capacity strain across 32 systems")
    pdf.para(f"The Capacity Strain Index (CSI) rose from {phase['Pre-Pandemic']:+.2f} before the pandemic to "
             f"{phase['Acute Pandemic']:+.2f} in the acute phase and peaked at {phase['Recovery']:+.2f} during recovery; it is "
             f"still {phase['Post-Pandemic']:+.2f} after the pandemic. Average ICU occupancy went from "
             f"{icu['Pre-Pandemic']:.1f}% to {icu['Acute Pandemic']:.1f}%. Most strained after the pandemic: "
             + ", ".join(f"{n} ({most.loc[n, 'Post-Pandemic']:+.2f})" for n in most.index[:5])
             + ". Least strained: " + ", ".join(least.index[:5]) + ".")
    pdf.para(f"Recorded respiratory illness averaged {n['resp_base']:.2f}% before the pandemic and peaked at "
             f"{n['resp_peak']:.2f}% in {n['resp_peak_q']}. "
             + (f"It first returned to its earlier level in {n['resp_back']}" if n["resp_back"] else
                "It did not return to its earlier level")
             + f" (within {n['resp_band']:.2f} percentage points of the pre-pandemic average, the 2018-19 range).")
    pdf.figure(core.FIGS / "11_csi_heatmap.png", "Figure 1. Capacity Strain Index by country and phase.", w=150)
    pdf.figure(core.FIGS / "01_icu_shock_by_country.png", "Figure 2. Change in ICU occupancy, Pre-Pandemic to Acute Pandemic, by country.", w=160)
    pdf.figure(core.FIGS / "02_ed_and_respiratory_trend.png", "Figure 3. ED 4-hour performance and respiratory illness, country mean.")

    pdf.add_page(); pdf.h1("2. Pandemic recovery: who cleared the backlog")
    counts = c.recovery_class.value_counts()
    nd = c.loc[core.NORDIC_DEU, "elective_recovery_pct"]
    rec = c[c.recovery_class == "Recovered"].index.tolist()
    not_rec = c[c.recovery_class == "Not recovered"].index.tolist()
    pdf.para(f"Recovery class by country: {counts.get('Recovered', 0)} Recovered, {counts.get('Partial', 0)} Partial, "
             f"{counts.get('Not recovered', 0)} Not recovered. Recovered: {', '.join(rec) or 'none'}. "
             + (f"Not recovered: {', '.join(not_rec)}. " if not_rec else "")
             + f"Case study, United Kingdom: {c.loc['United Kingdom', 'elective_recovery_pct']:.0f}% of its elective-wait "
             f"shock recovered by 2024, against {nd.min():.0f}-{nd.max():.0f}% in the Nordics and Germany.")
    w19, w21, med, lo, hi = n["ew"]
    pdf.para(f"Average elective waits rose from {w19:.1f} weeks in 2019 to {w21:.1f} in 2021. Waits rose in {n['ew_rose']} of "
             f"{len(c)} countries, but not by a similar amount: the rise ranged from {lo:.1f} to {hi:.1f} weeks (median "
             f"{med:.1f}). {n['ew_1wk']} countries were within 1 week of the median rise and {n['ew_2wk']} within 2 weeks.")
    pdf.para(f"UK waits were {n['uk_wait'][2019]:.1f} weeks in 2019, below the EU average of {n['eu_wait'][2019]:.1f}. By 2024 "
             f"they were {n['uk_wait'][2024]:.1f} weeks ({n['uk_wait'][2024] - n['uk_wait'][2019]:+.1f}), above the EU average of "
             f"{n['eu_wait'][2024]:.1f}. Figure 6 shows each year.")
    pdf.figure(core.FIGS / "12_recovery_scatter.png", "Figure 4. Elective backlog shock vs recovery by region (UK circled).", w=150)
    pdf.figure(core.FIGS / "03_elective_nordics_germany.png", "Figure 5. Elective waits from 2021, Nordics and Germany.", w=140)
    pdf.figure(core.FIGS / "04_elective_uk_vs_eu.png", "Figure 6. Elective waits, UK vs EU average.", w=140)

    pdf.add_page(); pdf.h1("3. Health spending and workforce")
    hic = n["hic_fall"]
    pdf.h2("Health spending: UK and EU")
    pdf.para(f"Across 2018-2024, UK health spending averaged ${n['uk_spend_all']:,.0f} per person a year, against "
             f"${n['eu_spend_all']:,.0f} across {n['spend_n'] - 1} EU countries "
             f"({100 * (n['uk_spend_all'] / n['eu_spend_all'] - 1):+.1f}%). The UK ranks {n['spend_rank']} of {n['spend_n']} "
             f"(1 = highest). The gap grew from ${n['eu_spend'][2018] - n['uk_spend'][2018]:,.0f} in 2018 to "
             f"${n['eu_spend'][2024] - n['uk_spend'][2024]:,.0f} in 2024.")
    pdf.h2("Burnout and staff vacancies")
    pdf.para(f"Average staff burnout peaked in {n['burnout'].idxmax()} at {n['burnout'].max():.1f} (0-100 index). From 2022 to "
             f"2024 it changed by {n['uk_fall']:+.1f} points in the UK, against an average of {hic.mean():+.1f} in the other "
             f"{len(hic)} high-income countries (range {hic.min():+.1f} to {hic.max():+.1f}). UK vacancies were "
             f"{n['uk_vac'][2024]:.1f}% in 2024, against an EU average of {n['eu_vac'][2024]:.1f}%.")
    pdf.para(f"Across all {len(core.workforce_full()):,} region-years, higher vacancy rates went with higher burnout "
             f"(Pearson r = {n['r']:.2f}). Each extra percentage point of vacancies was associated with {n['slope']:.2f} more "
             f"burnout points. After removing differences between countries' averages, r = {n['r_within']:.2f}. This is "
             "association, not proof of cause.")
    pdf.set_font("Helvetica", "", 8.5); pdf.set_fill_color(255)
    with pdf.table(col_widths=(18, 32, 32, 32, 32, 34), line_height=5, first_row_as_headings=True, text_align="CENTER") as tbl:
        tbl.row(["Year", "UK spend, USD per person", "EU spend, USD per person", "UK vacancy rate", "EU vacancy rate",
                 "Burnout index, all countries"])
        for y in n["uk_spend"].index:
            tbl.row([str(y), f"{n['uk_spend'][y]:,.0f}", f"{n['eu_spend'][y]:,.0f}", f"{n['uk_vac'][y]:.1f}%",
                     f"{n['eu_vac'][y]:.1f}%", f"{n['burnout'][y]:.1f}"])
    pdf.ln(1); pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(0, 4.5, t("Table 1. Spending, vacancies and burnout by year. " + core.FOOTER)); pdf.ln(2)
    pdf.figure(core.FIGS / "05_vacancy_vs_burnout.png", "Figure 7. Vacancy rate vs burnout, all region-years.", w=115)

    pdf.add_page(); pdf.h1("4. Resource efficiency and drivers")
    eff = c.sort_values("efficiency_residual", ascending=False)
    frontier = c[c.dea_score >= 0.999].index.tolist()
    pdf.para("Most efficient relative to spend and workforce (regression residual, 2023-24): "
             + ", ".join(f"{n} ({eff.loc[n, 'efficiency_residual']:+.2f})" for n in eff.index[:5])
             + ". Least efficient: " + ", ".join(eff.index[-5:][::-1]) + ". "
             + (f"On the DEA efficient frontier in every region: {', '.join(frontier)}. " if frontier else "")
             + "Length of stay is structural (beds per 1,000 is the dominant driver); elective waits follow "
             "the pandemic timeline; workforce supply is the factor most associated with recovery.")
    pdf.figure(core.FIGS / "13_efficiency_spend_vs_outcome.png", "Figure 8. Outcomes vs spending, Post-Pandemic.", w=160)
    pdf.figure(core.FIGS / "14_drivers_coefficients.png", "Figure 9. Drivers of elective waits and length of stay (standardised).", w=160)

    pdf.add_page(); pdf.h1("5. Long-running disease burden")
    cvd = group_mean(p, "cardiovascular_prevalence_pct", "who_region", [2018, 2024])
    dia = group_mean(p, "diabetes_prevalence_pct", "who_region", [2018, 2024])
    can = group_mean(p, "cancer_incidence_per_100k", "income_group", [2018, 2024])
    rows = sorted(cvd.index, key=lambda r: -(cvd.loc[r, 2024] - cvd.loc[r, 2018]))
    pdf.para("Cardiovascular and diabetes prevalence rose in every WHO region between 2018 and 2024 (percentage points): "
             + "; ".join(f"{r.replace(' Region', '')} CVD {cvd.loc[r, 2024] - cvd.loc[r, 2018]:+.2f}, diabetes "
                         f"{dia.loc[r, 2024] - dia.loc[r, 2018]:+.2f}" for r in rows)
             + f". Recorded cancer incidence rose in high-income countries ({can.loc['High income', 2018]:.0f} to "
             f"{can.loc['High income', 2024]:.0f} per 100k) and fell in low-income countries ({can.loc['Low income', 2018]:.0f} "
             f"to {can.loc['Low income', 2024]:.0f}). \"Recorded\" means diagnosed and reported: the gap may reflect diagnostic "
             "capacity and older populations, so it does not show that the true risk is lower in low-income countries.")
    pdf.figure(core.FIGS / "06_disease_trends.png", "Figure 10. Cardiovascular, diabetes and cancer trends.", w=170)

    pdf.add_page(); pdf.h1("6. Capacity release, supplies and waste")
    ex = c.drop(["Japan", "South Korea", "China"])
    top = ex.sort_values("releasable_bed_days_per_1000_pop", ascending=False)
    pdf.para(f"Bringing above-median regions to their income-group median length of stay and readmission rate would release "
             f"{ex.releasable_bed_days_m.sum():.0f}M bed-days a year ({100 * ex.releasable_bed_days_m.sum() / ex.occupied_bed_days_m.sum():.1f}% "
             f"of occupied bed-days, excluding Japan, South Korea and China): room for ~{ex.extra_patients_k.sum() / 1e3:.0f}M more "
             f"patients. Including those three "
             f"countries the total is {c.releasable_bed_days_m.sum():.0f}M, but their long stays partly reflect long-term care. "
             "Largest opportunity per 1,000 people: " + ", ".join(top.index[:5]) + ".")
    pdf.figure(core.FIGS / "15_releasable_bed_days.png", "Figure 11. Releasable bed-days by country.", w=150)
    pdf.para("Waste and environment: the dataset has no waste, energy or emissions records. Fewer bed-days may reduce clinical "
             "waste, but we do not estimate a total. WHO reports average hazardous waste of up to 0.5 kg per hospital bed per "
             "day in high-income countries and 0.2 kg in low-income countries, so one rate would not suit all 32 countries. "
             "Boards should use local waste audits and emissions data.")
    pdf.para("Supplies: the dataset has no inventory data. The accompanying platform demonstrates supply monitoring (days of cover against lead time, "
             "expiry risk) on SIMULATED stock linked to each region's bed-days; it is a method demonstration, not a finding.")

    pdf.add_page(); pdf.h1("7. Recommendations")
    for i, s in enumerate([
        "Release capacity before adding beds: target regions above their income-group median on length of stay and "
        "readmissions, starting with " + ", ".join(top.index[:3]) + ".",
        "Put workforce first in elective recovery: systems with more doctors and nurses per 1,000 recovered more of their "
        "backlog. Test a staff-led plan to cut UK waits, and track vacancies, burnout and waits together.",
        "Keep watching emergency care: no region has recovered 90% of its ED 4-hour shock; use the CSI as a quarterly "
        "early-warning measure.",
        "Plan for rising chronic disease: cardiovascular and diabetes prevalence are rising in every WHO region; low-income "
        "systems need diagnostic capacity so that cancer is detected, not just recorded.",
        "Manage supplies on days of cover against lead time once real inventory feeds are connected, so shortages and "
        "expiry waste are caught early.",
    ], 1):
        pdf.para(f"{i}. {s}")


def focus_sections(pdf, c):
    pdf.add_page(); pdf.h1("1. Capacity strain")
    pdf.para(f"{focus} ranks #{int(c.loc[focus, 'post_rank'])} of 32 on Post-Pandemic strain (CSI {c.loc[focus, 'Post-Pandemic']:+.2f}; "
             f"peak phase: {c.loc[focus, 'peak_phase']}). The most strained systems today are "
             + ", ".join(c.sort_values('post_rank').index[:5]) + ".")
    pdf.figure(core.FIGS / "11_csi_heatmap.png", "Figure 1. Capacity Strain Index by country and phase.", w=150)
    pdf.figure(core.FIGS / "02_ed_and_respiratory_trend.png", "Figure 2. ED 4-hour performance and respiratory illness, country mean.")
    pdf.add_page(); pdf.h1("2. Pandemic recovery")
    pdf.para(f"{focus}: {c.loc[focus, 'elective_recovery_pct']:.0f}% of the elective-wait shock recovered by 2024 "
             f"(class: {c.loc[focus, 'recovery_class']}). Recovered systems: "
             + ", ".join(c[c.recovery_class == "Recovered"].index) + ".")
    pdf.figure(core.FIGS / "12_recovery_scatter.png", "Figure 3. Elective backlog shock vs recovery by region (UK circled).", w=150)
    pdf.figure(core.FIGS / "04_elective_uk_vs_eu.png", "Figure 4. Elective waits, UK vs EU average.", w=140)
    pdf.add_page(); pdf.h1("3. Resource efficiency and drivers")
    pdf.para(f"{focus}: outcome score {c.loc[focus, 'outcome_score']:+.2f}, efficiency residual {c.loc[focus, 'efficiency_residual']:+.2f} "
             f"(rank {int(c.efficiency_residual.rank(ascending=False)[focus])} of 32), DEA score {c.loc[focus, 'dea_score']:.2f}. "
             "Length of stay is structural (beds per 1,000 is the dominant driver); elective waits follow the pandemic timeline, and "
             "workforce supply is the factor most associated with recovery.")
    pdf.figure(core.FIGS / "13_efficiency_spend_vs_outcome.png", "Figure 5. Outcomes vs spending, Post-Pandemic.", w=160)
    pdf.figure(core.FIGS / "05_vacancy_vs_burnout.png", "Figure 6. Vacancy rate vs burnout, all region-years.", w=130)
    pdf.add_page(); pdf.h1("4. Capacity release, supplies and waste")
    pdf.para(f"{focus}: {c.loc[focus, 'releasable_bed_days_m']:.2f}M bed-days per year releasable by bringing above-median "
             f"regions to the income-group median on length of stay and readmissions (~{c.loc[focus, 'extra_patients_k']:,.0f}k extra "
             "patients).")
    pdf.figure(core.FIGS / "15_releasable_bed_days.png", "Figure 7. Releasable bed-days by country.", w=150)
    sup = core.supply_status(surge).query("country_name == @focus")
    pdf.para(f"Supply position (simulated inventory, demand scenario +{surge}%): {int((sup.status == 'Shortage').sum())} shortage lines, "
             f"{int((sup.status == 'At risk').sum())} at risk, {int((sup.status == 'Expiry risk').sum())} with expiry risk "
             f"(~{sup.expiry_waste_units.sum():,.0f} units that would expire unused), across {sup.system_code.nunique()} regions.")

    if include_priorities:
        needs = core.all_needs(surge).query("country_name == @focus and status != 'OK'").head(n_actions)
        pdf.add_page(); pdf.h1(f"5. Priority action list: {focus}")
        pdf.image(io.BytesIO(priority_chart(needs)), w=170, x=20); pdf.ln(2)
        pdf.set_font("Helvetica", "", 7.5)
        with pdf.table(col_widths=(14, 18, 38, 62, 48), line_height=4.2, first_row_as_headings=True,
                       text_align="LEFT") as tbl:
            tbl.row([t(h) for h in ["Score", "Region", "Resource", "Evidence", "Recommended action"]])
            for _, r in needs.iterrows():
                tbl.row([t(f"{r.priority} ({r.band})"), t(r.system_code), t(r.resource), t(r.gap), t(r.action)])


def build_pdf(all_scope: bool) -> bytes:
    sc = core.load_scores(); c = sc["country"].set_index("country_name")
    pdf = Report(); pdf.set_auto_page_break(True, 16); pdf.set_margins(15, 15, 15)
    # cover / exec summary
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20); pdf.set_text_color(20, 60, 110)
    pdf.multi_cell(0, 10, t("Healthcare Capacity, Supplies and Waste")); pdf.set_text_color(0)
    pdf.set_font("Helvetica", "", 11)
    scope_txt = "Scope: all 32 countries (UK case study)" if all_scope else f"Focus: {focus}"
    pdf.multi_cell(0, 6, t(f"Evidence-led review for the regional health authority board  |  {scope_txt}  |  "
                           f"Generated {dt.date.today():%d %B %Y}  |  Team Moon"))
    pdf.ln(2); pdf.set_fill_color(255, 243, 205); pdf.set_font("Helvetica", "I", 8.5)
    pdf.multi_cell(0, 5, t("This report uses a synthetic dataset simulated for the 10Alytics training challenge. Figures "
                           "do not describe any real country or organisation and must not be cited as real-world evidence."), fill=True)
    pdf.ln(3)
    pdf.h1("Executive summary")
    for i, (title, text) in enumerate(core.headline_findings(), 1):
        pdf.h2(f"{i}. {title}"); pdf.para(text)
    pdf.set_fill_color(220, 237, 225); pdf.set_font("Helvetica", "B", 10)
    pdf.multi_cell(0, 5.5, t("Headline recommendation: " + core.HEADLINE_RECOMMENDATION), fill=True); pdf.ln(2)

    if all_scope:
        all_countries_sections(pdf, c)
    else:
        focus_sections(pdf, c)

    pdf.add_page(); pdf.h1("Method notes")
    for s in [
        "Aggregation: region values -> country mean (equal region weight) -> group mean (equal country weight).",
        "Capacity Strain Index: per region-quarter z-scores against the 2018-2024 panel of ICU occupancy (+), ED 4-hour % (-), "
        "elective wait (+), 30-day readmission (+), beds per 1,000 (-); averaged. Drop-one sensitivity: rank correlation 0.79-0.92.",
        "Recovery %: (worst quarter 2020 Q2-2022 Q4 - 2024 mean) / (worst - Pre-Pandemic mean). Shocks under 3x the pre-pandemic "
        "quarter-to-quarter SD are 'no material shock'. Class on elective backlog: >=90% Recovered, 50-90% Partial, <50% Not recovered.",
        "Efficiency: (a) output-oriented VRS Data Envelopment Analysis, inputs spend per capita, doctors + nurses per 1,000, beds per 1,000; "
        "outputs ED 4-hour %, 1/elective wait, 1/readmission, 1/length of stay; (b) residual of the outcome score regressed on log inputs "
        "and income-group dummies. Period 2023-2024.",
        "Drivers: region-year panel (1,484 rows); pooled OLS with year and income controls and within-region fixed effects, standard "
        "errors clustered by country; random forest with leave-countries-out cross-validation.",
        "Capacity release: occupied bed-days = beds per 1,000 x population x 365 x 85% occupancy (assumption). Benchmark = income-group "
        "median length of stay and readmission.",
        "Waste: no total is estimated, because hazardous-waste rates differ by country income level (WHO, 'Health-care waste' fact "
        "sheet, 24 October 2024) and the dataset has no waste records.",
    ] + ([
        "Respiratory illness: quarterly mean of country means. 'Returned' = first quarter after 2020 Q2 within the 2018-19 range "
        "(highest minus lowest quarter) of the Pre-Pandemic mean (2018 Q1-2020 Q1).",
        "Elective waits, 2019 vs 2021: change in each country's annual mean. 'Similar amount' = within 1 or 2 weeks of the median "
        "change across 32 countries.",
        "UK vs EU: UK mean against the equal-weight mean of the 10 EU countries in the dataset. Spending is USD per person, "
        "annualised; whole-period figures average all 28 quarters, 2018-2024. Vacancies use the annual survey.",
        "Burnout: mean of country means by survey year; change = 2024 minus 2022, UK against the mean of the other high-income "
        "countries. Vacancy vs burnout: Pearson correlation and least-squares slope across all region-years, not averaged by "
        "country; the second correlation subtracts each country's mean from both measures.",
        "Disease burden: region values -> country mean -> WHO-region or income-group mean, 2018 vs 2024. Cardiovascular and cancer "
        "rates are crude, not age-standardised; diabetes prevalence (ages 20 to 79) is age-adjusted.",
    ] if all_scope else []) + [
        "Projections: linear trend on each region's last 8 quarters with an ~80% prediction band.",
        "Supplies: inventory, usage rates, lead times and shelf lives are SIMULATED to demonstrate the platform; usage scales with each "
        "region's occupied bed-days from the dataset.",
    ]:
        pdf.para("- " + s, 8.5)
    pdf.h1("Caveats")
    for s in ["All figures are synthetic. Associations are not causes; with 32 countries, country-level tests have limited power.",
              "Crude mortality, cardiovascular and cancer rates are not age-standardised; recorded cancer incidence may reflect diagnostic capacity.",
              "Long stays in Japan, South Korea and China partly reflect long-term care in hospital beds, overstating their releasable bed-days.",
              "Supply alerts illustrate the method only until connected to real inventory systems."]:
        pdf.para("- " + s, 8.5)
    return bytes(pdf.output())


if st.button("Generate report", type="primary"):
    with st.spinner("Building PDF..."):
        st.session_state.report_pdf = build_pdf(all_scope)
        st.session_state.report_name = "all_countries" if all_scope else focus.replace(" ", "_")
if "report_pdf" in st.session_state:
    st.success(f"Report ready ({len(st.session_state.report_pdf) / 1024:,.0f} KB).")
    st.download_button("⬇️ Download PDF", st.session_state.report_pdf,
                       file_name=f"board_report_{st.session_state.report_name}.pdf", mime="application/pdf")
core.footer()
