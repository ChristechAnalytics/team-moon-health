import pandas as pd
import plotly.express as px
import streamlit as st

import core

focus = core.page_setup("Recovery", "🔄")
p, sc = core.perf_full(), core.load_scores()
st.title("🔄 Pandemic Recovery")
st.markdown("**Who absorbed the shock and who recovered?** For each region and metric: *baseline* = Pre-Pandemic mean, "
            "*worst* = worst quarter in 2020 Q2-2022 Q4, *recovery %* = share of that shock clawed back by 2024. "
            "Recovery class is set on the elective backlog: **Recovered** >= 90%, **Partial** 50-90%, **Not recovered** < 50%.")

cs = sc["country"].sort_values("elective_recovery_pct")
CLASS_COLOURS = {"Recovered": "#27AE60", "Partial": "#F39C12", "Not recovered": "#C0392B"}
fig = px.bar(cs, x="elective_recovery_pct", y="country_name", orientation="h", color="recovery_class",
             color_discrete_map=CLASS_COLOURS, labels={"elective_recovery_pct": "Elective backlog recovered by 2024 (%)",
                                                       "country_name": "", "recovery_class": ""},
             hover_data={"income_group": True})
fig.add_vline(x=90, line_dash="dash", line_color="grey"); fig.add_vline(x=50, line_dash="dot", line_color="grey")
fig.update_layout(height=650, margin=dict(t=20), yaxis=dict(categoryorder="array", categoryarray=list(cs.country_name)))
c1, c2 = st.columns([2, 3])
with c1:
    st.plotly_chart(fig, width="stretch")
with c2:
    reg = sc["region"].copy()
    reg["highlight"] = reg.country_name.where(reg.country_name == focus, "Other regions")
    shock = (p[p.pandemic_phase.isin(["Acute Pandemic", "Recovery"])].groupby("system_id").elective_wait_weeks.max()
             - p[p.pandemic_phase == "Pre-Pandemic"].groupby("system_id").elective_wait_weeks.mean()).rename("shock_weeks")
    reg = reg.merge(shock, on="system_id")
    fig2 = px.scatter(reg, x="shock_weeks", y="elective_wait_weeks_recovery_pct", color="highlight",
                      hover_name="system_code", hover_data={"country_name": True, "highlight": False},
                      color_discrete_map={focus: "#C0392B", "Other regions": "#95A5A6"},
                      labels={"shock_weeks": "Elective wait shock (weeks above baseline at worst)",
                              "elective_wait_weeks_recovery_pct": "Shock recovered by 2024 (%)", "highlight": ""})
    fig2.add_hline(y=90, line_dash="dash", line_color="grey"); fig2.add_hline(y=50, line_dash="dot", line_color="grey")
    fig2.update_layout(height=420, margin=dict(t=20))
    st.plotly_chart(fig2, width="stretch")
    k = reg[reg.country_name == focus]
    m1, m2, m3 = st.columns(3)
    m1.metric("Elective recovered", f"{k.elective_wait_weeks_recovery_pct.mean():.0f}%")
    m2.metric("ED 4-hour recovered", f"{k.ed_4hr_pct_recovery_pct.mean():.0f}%")
    m3.metric("ICU occupancy recovered", f"{k.icu_occupancy_pct_recovery_pct.mean():.0f}%")

st.subheader(f"{focus} vs benchmarks")
metric = st.selectbox("Metric", ["elective_wait_weeks", "ed_4hr_pct", "icu_occupancy_pct", "respiratory_illness_pct"],
                      format_func=lambda m: core.METRICS.get(m, ("Respiratory illness", "%"))[0])
s = p.groupby(["country_name", "is_eu_member", "date_id", "year_quarter"], as_index=False)[metric].mean()
series = pd.concat([
    s[s.country_name == focus].assign(series=focus),
    s[s.is_eu_member].groupby(["date_id", "year_quarter"], as_index=False)[metric].mean().assign(series="EU average (10)"),
    s[s.country_name.isin(core.NORDIC_DEU)].groupby(["date_id", "year_quarter"], as_index=False)[metric].mean()
     .assign(series="Nordics + Germany"),
])
base = s[(s.country_name == focus) & (s.date_id <= 9)][metric].mean()
fig3 = px.line(series, x="year_quarter", y=metric, color="series", markers=True, labels={"year_quarter": "", metric: ""})
fig3.add_hline(y=base, line_dash="dash", line_color="grey", annotation_text=f"{focus} pre-pandemic baseline")
fig3.add_vrect(x0="2020 Q2", x1="2021 Q3", fillcolor="grey", opacity=0.1, line_width=0)
fig3.update_layout(height=400, legend_title=None, margin=dict(t=20))
st.plotly_chart(fig3, width="stretch")

with st.expander("Country recovery table"):
    st.dataframe(cs[["country_name", "income_group", "elective_recovery_pct", "recovery_pct", "recovery_class"]]
                 .rename(columns={"recovery_pct": "composite_recovery_pct (elective, ED, ICU)"})
                 .set_index("country_name").style.format(precision=1), width="stretch")
core.footer()
