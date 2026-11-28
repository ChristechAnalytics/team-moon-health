import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scipy.stats import spearmanr

import core

focus = core.page_setup("Efficiency & Drivers", "⚖️")
sc = core.load_scores()
cs = sc["country"]
st.title("⚖️ Efficiency & Drivers")

tab1, tab2, tab3 = st.tabs(["Resource efficiency", "Drivers of waits & length of stay", "What separates the recovered"])
with tab1:
    st.markdown("**Who delivers the best outcomes for their resources?** (Post-Pandemic, 2023-2024). "
                "*Outcome score* = z-mean of ED 4-hour (+), elective wait (-), readmission (-), length of stay (-). "
                "*Efficiency residual* = outcome vs what spend, staff, beds and income group predict (> 0 = better than expected). "
                "*DEA score* = distance to the best-practice frontier (1.00 = on the frontier).")
    cs = cs.assign(is_focus=cs.country_name == focus)
    fig = px.scatter(cs, x="spend", y="outcome_score", color="income_group", size="staff", text="country_name", log_x=True,
                     labels={"spend": "Health spend per person, USD (log)", "outcome_score": "Outcome score (higher = better)",
                             "income_group": "", "staff": "Staff per 1,000"})
    fig.update_traces(textposition="top center", textfont_size=9)
    fig.update_layout(height=520, margin=dict(t=20))
    st.plotly_chart(fig, width="stretch")
    t = cs.sort_values("efficiency_residual", ascending=False)[
        ["country_name", "income_group", "spend", "staff", "outcome_score", "dea_score", "efficiency_residual"]]
    t.insert(0, "rank", range(1, len(t) + 1))
    st.dataframe(t.set_index("country_name").style.format(
        {"spend": "${:,.0f}", "staff": "{:.1f}", "outcome_score": "{:+.2f}", "dea_score": "{:.2f}", "efficiency_residual": "{:+.2f}"})
        .background_gradient(subset=["efficiency_residual"], cmap="RdYlGn"), width="stretch", height=420)
    st.caption("The two methods agree only moderately (Spearman 0.47): present both. DEA flatters very low-spend systems "
               "(they sit on the input frontier by construction); the residual adjusts for income group.")

with tab2:
    st.markdown("Region-year panel (212 regions x 7 years). Bars show the effect of a 1-SD rise in each driver with 95% CI "
                "(standard errors clustered by country). **Pooled** compares regions with each other; **within-region** "
                "uses only changes over time inside each region.")
    for target, title in [("elective_wait_weeks", "Elective wait (weeks)"), ("avg_length_of_stay_days", "Average length of stay (days)")]:
        d = sc["drivers"][target]
        fig = go.Figure()
        for col, lo, hi, name in [("coef_per_1sd", "ci95_low", "ci95_high", "Pooled (between regions)"),
                                  ("fe_coef_per_1sd", "fe_ci95_low", "fe_ci95_high", "Within-region (over time)")]:
            fig.add_trace(go.Scatter(x=d[col], y=d.index, mode="markers", name=name,
                                     error_x=dict(type="data", symmetric=False, array=d[hi] - d[col], arrayminus=d[col] - d[lo])))
        fig.add_vline(x=0, line_color="grey")
        fig.update_layout(title=title, height=360, margin=dict(t=40), xaxis_title="Effect of +1 SD driver")
        st.plotly_chart(fig, width="stretch")
    st.info("**Reading it:** length of stay is structural (more beds -> longer stays; more spend and doctors -> shorter), and "
            "barely moves with year-to-year workforce changes. Elective waits follow the pandemic timeline; no spend or "
            "workforce driver separates regions once year and income group are controlled. That is a valid null finding.")

with tab3:
    st.markdown("**What distinguishes countries that cleared their elective backlog?** Spearman rank correlation with "
                "elective recovery %, 32 countries (and excluding the UK outlier).")
    p, w = core.perf_full(), core.workforce_full()
    feats = pd.DataFrame({
        "Health spend per person (2023-24)": p[p.year >= 2023].groupby("country_name").health_spend_per_capita_usd.mean(),
        "Doctors + nurses per 1,000 (2023-24)": w[w.survey_year >= 2023].assign(s=lambda d: d.doctors_per_1000 + d.nurses_per_1000)
                                                .groupby("country_name").s.mean(),
        "Vacancy rate (2023-24)": w[w.survey_year >= 2023].groupby("country_name").vacancy_rate_pct.mean(),
        "Burnout fall 2022-24": w[w.survey_year == 2022].groupby("country_name").burnout_index.mean()
                                 - w[w.survey_year == 2024].groupby("country_name").burnout_index.mean(),
        "Beds per 1,000 (2023-24)": p[p.year >= 2023].groupby("country_name").beds_per_1000.mean(),
    }).join(cs.set_index("country_name").elective_recovery_pct)
    rows = []
    for f in feats.columns.drop("elective_recovery_pct"):
        a = spearmanr(feats[f], feats.elective_recovery_pct)
        b = spearmanr(feats.drop("United Kingdom")[f], feats.drop("United Kingdom").elective_recovery_pct)
        rows.append({"factor": f, "rho (32)": a.statistic, "p (32)": a.pvalue, "rho (excl. UK)": b.statistic, "p (excl. UK)": b.pvalue})
    st.dataframe(pd.DataFrame(rows).set_index("factor").style.format("{:.2f}"), width="stretch")
    fx = st.selectbox("Plot factor", feats.columns.drop("elective_recovery_pct"), index=1)
    fig = px.scatter(feats.reset_index(), x=fx, y="elective_recovery_pct", text="country_name", trendline=None,
                     labels={"elective_recovery_pct": "Elective backlog recovered (%)"})
    fig.update_traces(textposition="top center", textfont_size=9)
    fig.update_layout(height=450, margin=dict(t=20))
    st.plotly_chart(fig, width="stretch")
    st.caption("With 32 countries |rho| > ~0.35 is needed for p < 0.05. Associations only, not causes.")
core.footer()
