import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import core

focus = core.page_setup("Capacity Strain", "📈")
p, sc = core.perf_full(), core.load_scores()
st.title("📈 Capacity Strain")
st.markdown("**Where are systems most stretched?** The Capacity Strain Index (CSI) combines ICU occupancy, "
            "ED 4-hour performance, elective waits, readmissions and beds per 1,000 into one score "
            "(z-units vs the 2018-2024 panel; higher = more strain).")

phase = st.radio("Pandemic phase", core.PHASES, index=3, horizontal=True)
cs = sc["country"]
left, right = st.columns([3, 2])
with left:
    fig = px.choropleth(cs, locations="iso3", color=phase, hover_name="country_name",
                        color_continuous_scale="RdYlGn_r", range_color=(-1.2, 1.2),
                        labels={phase: "CSI"})
    fig.update_layout(height=420, margin=dict(l=0, r=0, t=10, b=0), geo=dict(showframe=False, projection_type="natural earth"))
    st.plotly_chart(fig, width="stretch")
with right:
    rk = cs.sort_values(phase, ascending=True)
    fig = px.bar(rk, x=phase, y="country_name", orientation="h", color=phase,
                 color_continuous_scale="RdYlGn_r", range_color=(-1.2, 1.2), labels={phase: "CSI", "country_name": ""})
    fig.update_layout(height=620, coloraxis_showscale=False, margin=dict(t=10))
    fig.update_traces(marker_line_width=[2 if n == focus else 0 for n in rk.country_name], marker_line_color="black")
    st.plotly_chart(fig, width="stretch")

st.subheader(f"{focus}: regions and 4-quarter projection")
metric = st.selectbox("Metric", list(core.METRICS), format_func=lambda m: f"{core.METRICS[m][0]} ({core.METRICS[m][1]})")
label, unit, worse = core.METRICS[metric]
fp = p[p.country_name == focus]
regions = sorted(fp.system_code.unique())
sel = st.multiselect("Regions", regions, default=regions[:4])
fc = core.region_forecasts(metric)
fig = go.Figure()
palette = px.colors.qualitative.Plotly
for i, code in enumerate(sel):
    g = fp[fp.system_code == code].sort_values("date_id")
    sid = g.system_id.iloc[0]
    f = fc[fc.system_id == sid]
    colour = palette[i % len(palette)]
    fig.add_trace(go.Scatter(x=g.year_quarter, y=g[metric], mode="lines", name=code, line=dict(color=colour)))
    fig.add_trace(go.Scatter(x=list(f.year_quarter) + list(f.year_quarter[::-1]), y=list(f.upper) + list(f.lower[::-1]),
                             fill="toself", opacity=0.15, line=dict(width=0), showlegend=False, hoverinfo="skip",
                             fillcolor=colour))
    fig.add_trace(go.Scatter(x=[g.year_quarter.iloc[-1]] + list(f.year_quarter), y=[g[metric].iloc[-1]] + list(f.forecast),
                             mode="lines", line=dict(dash="dot", color=colour), name=f"{code} projection", showlegend=False))
fig.add_vrect(x0="2020 Q2", x1="2021 Q3", fillcolor="grey", opacity=0.1, line_width=0)
fig.add_vline(x="2024 Q4", line_dash="dash", line_color="grey")
fig.update_layout(height=420, yaxis_title=f"{label} ({unit})", margin=dict(t=20))
st.plotly_chart(fig, width="stretch")
st.caption("Projection: linear trend on each region's last 8 quarters (2023-2024) with an ~80% prediction band. "
           "Quarterly series in this dataset carry no seasonality by design.")

st.subheader(f"{focus}: regional strain league table (Post-Pandemic)")
post = fp[fp.pandemic_phase == "Post-Pandemic"].groupby("system_code")[list(core.METRICS)].mean().sort_values("csi", ascending=False)
st.dataframe(post.style.format("{:.2f}").background_gradient(subset=["csi"], cmap="RdYlGn_r"), width="stretch")
core.footer()
