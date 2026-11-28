"""Health Capacity Navigator: home / executive overview.  Run:  streamlit run app/Home.py"""
import plotly.express as px
import streamlit as st

import core

focus = core.page_setup("Overview")
p, sc = core.perf_full(), core.load_scores()
needs = core.all_needs()

st.title(f"🏥 {core.APP_NAME}")
st.markdown("**An integrated capacity, workforce and supply management platform for health system boards.** "
            "Built on 212 health system regions across 32 countries, 2018-2024.")
st.info(core.FOOTER, icon="ℹ️")

c = sc["country"].set_index("country_name")
focus_needs = needs[needs.country_name == focus]
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Regions monitored", f"{p.system_id.nunique()}", f"{p.country_id.nunique()} countries", delta_color="off")
k2.metric(f"{focus}: strain rank", f"#{int(c.loc[focus, 'post_rank'])} of 32",
          f"CSI {c.loc[focus, 'Post-Pandemic']:+.2f}", delta_color="off")
k3.metric(f"{focus}: elective backlog recovered", f"{c.loc[focus, 'elective_recovery_pct']:.0f}%",
          c.loc[focus, "recovery_class"], delta_color="off")
k4.metric(f"{focus}: critical + high needs", f"{focus_needs.band.isin(['Critical', 'High']).sum()}",
          f"{(focus_needs.band == 'Critical').sum()} critical", delta_color="off")
k5.metric(f"{focus}: releasable bed-days / yr", f"{c.loc[focus, 'releasable_bed_days_m']:.2f}M",
          f"~{c.loc[focus, 'extra_patients_k']:,.0f}k extra patients", delta_color="off")

st.subheader("Key findings for the board")
for i, (title, text) in enumerate(core.headline_findings(), 1):
    with st.container(border=True):
        st.markdown(f"**{i}. {title}**")
        st.write(text)
st.success(f"**Headline recommendation:** {core.HEADLINE_RECOMMENDATION}", icon="🎯")

st.subheader("Strain through the pandemic")
s = (p.groupby(["country_name", "date_id", "year_quarter"], as_index=False).csi.mean())
glob = s.groupby(["date_id", "year_quarter"], as_index=False).csi.mean().assign(series="All countries")
foc = s[s.country_name == focus][["date_id", "year_quarter", "csi"]].assign(series=focus)
import pandas as pd
fig = px.line(pd.concat([glob, foc]), x="year_quarter", y="csi", color="series", markers=True,
              labels={"csi": "Capacity Strain Index (higher = more strain)", "year_quarter": ""})
fig.add_vrect(x0="2020 Q2", x1="2021 Q3", fillcolor="grey", opacity=0.12, line_width=0, annotation_text="Acute pandemic")
fig.update_layout(height=380, legend_title=None, margin=dict(t=30))
st.plotly_chart(fig, width="stretch")

st.subheader("What's in the platform")
cols = st.columns(5)
pages = [("📈 Capacity Strain", "Where systems are most stretched, with 4-quarter projections."),
         ("🔄 Recovery", "Who cleared the pandemic backlog and who did not."),
         ("⚖️ Efficiency & Drivers", "Outcomes per dollar and per staff member; what drives waits and stays."),
         ("📦 Resource Planner", "What is running short, what is needed, and what to do first."),
         ("📄 Board Report", "Download a PDF report built from the live analysis.")]
for col, (t, d) in zip(cols, pages):
    with col.container(border=True):
        st.markdown(f"**{t}**")
        st.caption(d)
core.footer()
