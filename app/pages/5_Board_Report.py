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


def build_pdf() -> bytes:
    sc = core.load_scores(); c = sc["country"].set_index("country_name")
    pdf = Report(); pdf.set_auto_page_break(True, 16); pdf.set_margins(15, 15, 15)
    # cover / exec summary
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20); pdf.set_text_color(20, 60, 110)
    pdf.multi_cell(0, 10, t("Healthcare Capacity, Supplies and Waste")); pdf.set_text_color(0)
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, t(f"Evidence-led review for the regional health authority board  |  Focus: {focus}  |  "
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

    # analysis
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
             f"patients; ~{c.loc[focus, 'hazardous_waste_t']:,.0f} t hazardous waste avoided).")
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
        "median length of stay and readmission. Hazardous waste factor 0.5 kg per bed-day (WHO 'Health-care waste' fact sheet, 2018; upper bound).",
        "Projections: linear trend on each region's last 8 quarters with an ~80% prediction band.",
        "Supplies: inventory, usage rates, lead times and shelf lives are SIMULATED to demonstrate the platform; usage scales with each "
        "region's occupied bed-days from the dataset.",
    ]:
        pdf.para("- " + s, 8.5)
    pdf.h1("Caveats")
    for s in ["All figures are synthetic. Associations are not causes; with 32 countries, country-level tests have limited power.",
              "Crude mortality, cardiovascular and cancer rates are not age-standardised; recorded cancer incidence reflects diagnostic capacity.",
              "Long stays in Japan, South Korea and China partly reflect long-term care in hospital beds, overstating their releasable bed-days.",
              "Supply alerts illustrate the method only until connected to real inventory systems."]:
        pdf.para("- " + s, 8.5)
    return bytes(pdf.output())


if st.button("Generate report", type="primary"):
    with st.spinner("Building PDF..."):
        st.session_state.report_pdf = build_pdf()
        st.session_state.report_focus = focus
if "report_pdf" in st.session_state:
    st.success(f"Report ready ({len(st.session_state.report_pdf) / 1024:,.0f} KB).")
    st.download_button("⬇️ Download PDF", st.session_state.report_pdf,
                       file_name=f"board_report_{st.session_state.report_focus.replace(' ', '_')}.pdf", mime="application/pdf")
core.footer()
