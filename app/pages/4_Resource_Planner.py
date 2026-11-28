import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import core

focus = core.page_setup("Resource Planner", "📦")
st.title("📦 Resource Planner")
st.markdown("**What is running short, what is needed, and what comes first?** Every resource line gets a status and a "
            "0-100 priority score (severity x criticality). Bands: "
            + " · ".join(f"**{n}** >= {c}" for n, c in core.BANDS[:-1]) + " · **Low** below 30.")
st.warning(core.SIM_NOTE, icon="🧪")

c1, c2, c3 = st.columns([2, 2, 3])
regions = sorted(core.load_scores()["region"].query("country_name == @focus").system_code)
region = c1.selectbox("Region", ["All regions"] + regions)
surge = c2.slider("Demand scenario (bed-day surge %)", 0, 50, 0, 5,
                  help="Stress-test supplies: raises daily usage for every item. +20-30% resembles the acute-pandemic ICU rise.")
cats = c3.multiselect("Categories", ["Capacity", "Workforce", "Supplies", "Efficiency"],
                      default=["Capacity", "Workforce", "Supplies", "Efficiency"])

needs = core.all_needs(surge)
scope = needs[(needs.country_name == focus) & needs.category.isin(cats)]
if region != "All regions":
    scope = scope[scope.system_code == region]

m = st.columns(5)
for col, b in zip(m, ["Critical", "High", "Medium", "Low"]):
    col.metric(f"{b} priority", int((scope.band == b).sum()))
sup = core.supply_status(surge)
sup_scope = sup[(sup.country_name == focus) & ((sup.system_code == region) if region != "All regions" else True)]
m[4].metric("Supply lines short / at risk", int(sup_scope.status.isin(["Shortage", "At risk"]).sum()),
            f"{int((sup_scope.status == 'Expiry risk').sum())} expiry-risk lines", delta_color="off")

st.subheader("Priority action list")
top = scope[scope.status != "OK"].head(200)
st.dataframe(
    top[["band", "priority", "system_code", "category", "resource", "status", "gap", "action"]],
    column_config={"priority": st.column_config.ProgressColumn("priority", min_value=0, max_value=100, format="%d"),
                   "band": st.column_config.TextColumn("band"), "gap": st.column_config.TextColumn("evidence", width="large"),
                   "action": st.column_config.TextColumn("recommended action", width="large")},
    hide_index=True, width="stretch", height=420)
st.download_button("⬇️ Download priority list (CSV)", top.to_csv(index=False).encode("utf-8"),
                   file_name=f"priority_list_{focus.replace(' ', '_')}_{region.replace(' ', '_')}.csv", mime="text/csv")

left, right = st.columns(2)
with left:
    st.subheader("Supplies: days of cover vs lead time")
    agg = (sup_scope.groupby(["item", "criticality", "lead_time_days"], as_index=False)
           .agg(stock=("stock_units", "sum"), usage=("daily_usage", "sum"), waste=("expiry_waste_units", "sum")))
    agg["days_of_cover"] = agg.stock / agg.usage
    agg = agg.sort_values("days_of_cover")
    colours = ["#C0392B" if c < l else "#E67E22" if c < l * 1.5 + core.SAFETY_DAYS else "#27AE60"
               for c, l in zip(agg.days_of_cover, agg.lead_time_days)]
    fig = go.Figure(go.Bar(x=agg.days_of_cover, y=agg.item, orientation="h", marker_color=colours, name="Days of cover"))
    fig.add_trace(go.Scatter(x=agg.lead_time_days, y=agg.item, mode="markers", marker=dict(symbol="line-ns-open", size=18,
                             color="black", line_width=3), name="Lead time"))
    fig.update_layout(height=380, margin=dict(t=10), xaxis_title="Days", legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, width="stretch")
    st.caption("Red = cover below lead time (stock-out before resupply). Amber = inside the safety window. Aggregated "
               "over the selected scope, so individual regions can be short even when the total looks healthy.")
with right:
    st.subheader("Supply status mix")
    mix = sup_scope.groupby(["item", "status"]).size().reset_index(name="lines")
    fig = px.bar(mix, x="lines", y="item", color="status", orientation="h",
                 color_discrete_map={"Shortage": "#C0392B", "At risk": "#E67E22", "Expiry risk": "#8E44AD",
                                     "Overstock": "#3498DB", "OK": "#27AE60"}, labels={"item": "", "lines": "region-item lines"})
    fig.update_layout(height=380, margin=dict(t=10), legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, width="stretch")
    w_units = sup_scope.expiry_waste_units.sum()
    st.caption(f"Expiry risk = stock that will not be used before its oldest batch expires: ~{w_units:,.0f} units in scope. "
               "Redistributing to higher-use regions avoids waste and unnecessary procurement.")

st.subheader("Capacity and workforce position by region")
cap = core.capacity_needs().query("country_name == @focus")
if region != "All regions":
    cap = cap[cap.system_code == region]
piv = cap.pivot_table(index="system_code", columns="resource", values="priority", aggfunc="max")
fig = px.imshow(piv, color_continuous_scale="YlOrRd", zmin=0, zmax=100, text_auto=True, aspect="auto",
                labels=dict(color="priority"))
fig.update_layout(height=max(250, 32 * len(piv) + 120), margin=dict(t=10))
st.plotly_chart(fig, width="stretch")

with st.expander("How the priority score works"):
    st.markdown(f"""
- **Supplies (simulated):** days of cover = stock / daily usage, where usage scales with each region's occupied bed-days
  (from the dataset) x a per-bed-day rate. *Shortage* if cover < lead time; *At risk* if cover < 1.5 x lead time + {core.SAFETY_DAYS} d;
  *Expiry risk* if stock exceeds what can be used before the oldest batch expires; *Overstock* if cover > {core.OVERSTOCK_DAYS} d.
  Reorder quantity tops cover up to lead time + {core.SAFETY_DAYS} d safety + {core.REVIEW_DAYS} d review period.
  Criticality weight: Critical 1.0, Important 0.75, Routine 0.5.
- **ICU capacity:** peak of the 4-quarter trend projection of ICU occupancy; severity rises from 80% to 95%.
- **Elective capacity:** 2024 wait vs the region's own pre-pandemic baseline.
- **Doctors / Nurses:** 2024 staff per 1,000 vs the income-group median; gap converted to FTE using region population.
- **Workforce wellbeing:** vacancy rate above peer median and burnout index above 60.
- **Bed-days:** releasable bed-days from closing length-of-stay and readmission gaps to the income-group median.
""")
core.footer(simulated=True)
