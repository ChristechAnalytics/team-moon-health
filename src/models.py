"""Core models for the 10Alytics 2026 Health Track (Team Moon).

Run from the project root:  python src/models.py
Outputs:
  outputs/findings_models.md            narrative tables for the report
  outputs/powerbi/*.csv                 region / country scores to load into Power BI
  outputs/figures/1x_*.png              charts (synthetic-data footer on each)

Models
  A. Capacity Strain Index (CSI)        which systems are most strained, by phase
  B. Recovery classification            which systems recovered from the pandemic shock
  C. Resource efficiency                DEA frontier + regression residual (outcome vs resources)
  D. Drivers                            what links spend / workforce to waits and length of stay
  E. Waste & capacity lens              bed-days releasable by closing LOS / readmission gaps

Aggregation convention: region -> country mean (equal region weight) -> group mean
(equal country weight), unless stated.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.stats import spearmanr
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import r2_score, silhouette_score
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "outputs" / "figures"
PBI = ROOT / "outputs" / "powerbi"
for d in (FIG, PBI):
    d.mkdir(parents=True, exist_ok=True)
FOOTER = "Synthetic data: simulated for the 10Alytics training challenge, not real-world evidence."
PHASES = ["Pre-Pandemic", "Acute Pandemic", "Recovery", "Post-Pandemic"]
RNG = 42

# External / assumed factors for the waste lens. Each is an ASSUMPTION, not from the dataset.
FACTORS = {
    "general_bed_occupancy": (0.85, "Assumed general & acute bed occupancy (common planning level); not in dataset"),
    "hazardous_waste_kg_per_bed_day": (0.5, "WHO fact sheet 'Health-care waste' (2018): high-income countries generate on "
                                            "average up to 0.5 kg hazardous waste per hospital bed per day"),
}
lines: list[str] = []


def out(s: str = "") -> None:
    print(s)
    lines.append(s)


def table(df, fmt="{:.2f}") -> None:
    if isinstance(df, pd.Series):
        df = df.to_frame()
    out("```\n" + df.to_string(float_format=lambda x: fmt.format(x)) + "\n```\n")


def save(fig, name: str) -> None:
    fig.text(0.01, 0.005, FOOTER, fontsize=7, color="grey", ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(FIG / name, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------- load
DATA = ROOT / "10alytics_resources"
read = lambda f: pd.read_csv(DATA / f, encoding="utf-8-sig")
country, date, system = read("country.csv"), read("date.csv"), read("health_system.csv")
perf, wf = read("fact_health_performance.csv"), read("workforce.csv")
cty = country[["country_id", "country_name", "iso3", "who_region", "income_group", "is_eu_member", "healthcare_model"]]
p = (perf.merge(date[["date_id", "year", "year_quarter", "pandemic_phase"]], on="date_id")
         .merge(cty, on="country_id")
         .merge(system[["system_id", "system_code", "population_thousands"]], on="system_id"))
p["pandemic_phase"] = pd.Categorical(p.pandemic_phase, PHASES, ordered=True)
regions = system[["system_id", "system_code", "country_id", "area_type", "population_thousands"]].merge(cty, on="country_id")

out("# Models: findings\n")
out(f"_{FOOTER}_\n")

# ================================================================ A. Capacity Strain Index
out("## A. Capacity Strain Index (CSI)\n")
CSI_COMPONENTS = {"icu_occupancy_pct": +1, "ed_4hr_pct": -1, "elective_wait_weeks": +1,
                  "readmission_30d_pct": +1, "beds_per_1000": -1}
out("Method: for every region-quarter, z-score each component against the full 2018-2024 panel "
    "(so scores are comparable across time), flip sign so higher = more strain, and average. "
    "Components (sign): " + ", ".join(f"{k} ({'+' if v > 0 else '-'})" for k, v in CSI_COMPONENTS.items()) + ".\n")


def csi(df, comps):
    z = pd.DataFrame({k: s * (df[k] - df[k].mean()) / df[k].std() for k, s in comps.items()})
    return z.mean(axis=1)


p["csi"] = csi(p, CSI_COMPONENTS)
csi_phase = p.groupby(["country_name", "pandemic_phase"], observed=True).csi.mean().unstack()
csi_phase["peak_phase"] = csi_phase[PHASES].idxmax(axis=1)
csi_phase = csi_phase.sort_values("Post-Pandemic", ascending=False)
csi_phase["post_rank"] = range(1, len(csi_phase) + 1)
out("CSI by country and phase (higher = more strained), sorted by Post-Pandemic strain:\n")
table(csi_phase, "{:.2f}")
glob = p.groupby(["country_id", "pandemic_phase"], observed=True).csi.mean().groupby("pandemic_phase", observed=True).mean()
out("All-country CSI by phase: " + ", ".join(f"{k} {v:+.2f}" for k, v in glob.items()) + "\n")

# sensitivity: drop one component at a time, compare Post-Pandemic country ranking
base_rank = csi_phase["Post-Pandemic"]
sens = {}
for drop in CSI_COMPONENTS:
    alt = p.assign(c=csi(p, {k: v for k, v in CSI_COMPONENTS.items() if k != drop}))
    alt = alt[alt.pandemic_phase == "Post-Pandemic"].groupby("country_name").c.mean()
    sens[f"without {drop}"] = spearmanr(base_rank, alt.reindex(base_rank.index)).statistic
out("Sensitivity (Spearman rank correlation of Post-Pandemic country ranking vs full index):\n")
table(pd.Series(sens, name="spearman_rho"), "{:.2f}")

fig, ax = plt.subplots(figsize=(10, 8))
im = ax.imshow(csi_phase[PHASES].values, cmap="RdYlGn_r", aspect="auto", vmin=-1.2, vmax=1.2)
ax.set_xticks(range(4)); ax.set_xticklabels(PHASES)
ax.set_yticks(range(len(csi_phase))); ax.set_yticklabels(csi_phase.index, fontsize=8)
for i in range(len(csi_phase)):
    for j in range(4):
        ax.text(j, i, f"{csi_phase[PHASES].iat[i, j]:.2f}", ha="center", va="center", fontsize=6.5)
fig.colorbar(im, ax=ax, label="CSI (z units, higher = more strain)")
ax.set_title("Capacity Strain Index by country and pandemic phase")
save(fig, "11_csi_heatmap.png")

# ================================================================ B. Recovery classification
out("## B. Recovery classification\n")
REC_METRICS = {"elective_wait_weeks": +1, "ed_4hr_pct": -1, "icu_occupancy_pct": +1}  # +1 = higher is worse
out("Method, per region and metric: baseline = Pre-Pandemic mean (2018 Q1-2020 Q1); shock = worst quarter "
    "in Acute + Recovery (2020 Q2-2022 Q4); latest = 2024 mean. Shock depth = worst - baseline (in the 'worse' "
    "direction). Recovery % = share of the shock clawed back = (worst - latest) / (worst - baseline). "
    "A shock smaller than 3x the region's pre-pandemic quarter-to-quarter SD counts as 'no material shock'. "
    "Recovery class is set on the elective backlog (the metric that separates systems): >=90% Recovered, "
    "50-90% Partial, <50% Not recovered. ED and ICU recovery are reported alongside; a composite mean is kept "
    "for reference but hides the spread, because ED recovery is ~50% almost everywhere and ICU ~100%.\n")

rec_rows = []
for sid, g in p.groupby("system_id"):
    g = g.sort_values("date_id")
    row = {"system_id": sid}
    for m, worse in REC_METRICS.items():
        pre = g.loc[g.pandemic_phase == "Pre-Pandemic", m]
        mid = g.loc[g.pandemic_phase.isin(["Acute Pandemic", "Recovery"]), m]
        latest = g.loc[g.year == 2024, m].mean()
        base = pre.mean()
        worst = mid.max() if worse > 0 else mid.min()
        depth = worse * (worst - base)
        row[f"{m}_baseline"], row[f"{m}_worst"], row[f"{m}_2024"] = base, worst, latest
        row[f"{m}_shock"] = depth
        material = depth > 3 * pre.std()
        row[f"{m}_recovery_pct"] = 100 * (worse * (worst - latest)) / depth if material else np.nan
    rec_rows.append(row)
rec = pd.DataFrame(rec_rows).merge(regions, on="system_id")
rec_cols = [f"{m}_recovery_pct" for m in REC_METRICS]
rec["recovery_pct"] = rec[rec_cols].clip(upper=120).mean(axis=1)
CLASS_BINS, CLASS_LABELS = [-np.inf, 50, 90, np.inf], ["Not recovered", "Partial", "Recovered"]
rec["recovery_class"] = pd.cut(rec.elective_wait_weeks_recovery_pct, CLASS_BINS, labels=CLASS_LABELS, right=False).astype(str)
rec.loc[rec.elective_wait_weeks_recovery_pct.isna(), "recovery_class"] = "No material shock"
rec["ed_recovery_class"] = pd.cut(rec.ed_4hr_pct_recovery_pct, CLASS_BINS, labels=CLASS_LABELS, right=False).astype(str)

out("Regions per class (212 regions), elective backlog vs ED 4-hour:\n")
table(pd.DataFrame({"elective": rec.recovery_class.value_counts(), "ed_4hr": rec.ed_recovery_class.value_counts()}).fillna(0), "{:.0f}")
out("Material-shock share and median recovery % by metric:\n")
table(pd.DataFrame({"regions_with_material_shock": rec[rec_cols].notna().sum(),
                    "median_recovery_pct": rec[rec_cols].median()}), "{:.1f}")

rec_c = rec.groupby(["country_name", "income_group"])[rec_cols + ["recovery_pct"]].mean().reset_index()
rec_c["recovery_class"] = pd.cut(rec_c.elective_wait_weeks_recovery_pct, CLASS_BINS, labels=CLASS_LABELS, right=False).astype(str)
rec_c = rec_c.sort_values("elective_wait_weeks_recovery_pct")
out("Country recovery (mean of region recovery %, capped at 120% per metric in the composite; class from elective):\n")
table(rec_c.set_index("country_name"), "{:.1f}")

# archetypes: k-means on shock depth and recovery for the two metrics nearly every region shocked on
feat_cols = ["elective_wait_weeks_shock", "elective_wait_weeks_recovery_pct", "ed_4hr_pct_shock", "ed_4hr_pct_recovery_pct"]
km_df = rec.dropna(subset=feat_cols).copy()
Xk = StandardScaler().fit_transform(km_df[feat_cols].clip(upper=km_df[feat_cols].quantile(0.99), axis=1))
sil = {k: silhouette_score(Xk, KMeans(k, n_init=20, random_state=RNG).fit_predict(Xk)) for k in range(2, 7)}
best_k = max(sil, key=sil.get)
km_df["archetype"] = KMeans(best_k, n_init=20, random_state=RNG).fit_predict(Xk)
prof = km_df.groupby("archetype")[feat_cols].mean()
prof["regions"] = km_df.archetype.value_counts()
prof["countries (top 6 by region count)"] = km_df.groupby("archetype").country_name.agg(
    lambda s: ", ".join(s.value_counts().index[:6]))
out(f"Recovery archetypes: k-means on {feat_cols}; k chosen by silhouette "
    f"({', '.join(f'k={k}: {v:.2f}' for k, v in sil.items())}) -> k={best_k}. "
    f"{len(km_df)} regions had a material shock on both metrics.\n")
table(prof, "{:.1f}")
rec = rec.merge(km_df[["system_id", "archetype"]], on="system_id", how="left")

fig, ax = plt.subplots(figsize=(8, 6))
for a, d in km_df.groupby("archetype"):
    ax.scatter(d.elective_wait_weeks_shock, d.elective_wait_weeks_recovery_pct.clip(upper=150), s=14, alpha=0.7, label=f"Archetype {a}")
uk = km_df[km_df.country_name == "United Kingdom"]
ax.scatter(uk.elective_wait_weeks_shock, uk.elective_wait_weeks_recovery_pct.clip(upper=150), s=40, facecolors="none", edgecolors="k", label="UK regions")
ax.axhline(90, ls="--", c="grey"); ax.axhline(50, ls=":", c="grey")
ax.set_xlabel("Elective wait shock (weeks above pre-pandemic baseline at worst)")
ax.set_ylabel("Share of shock recovered by 2024 (%)")
ax.set_title("Elective backlog: shock depth vs recovery, by region"); ax.legend(fontsize=8)
save(fig, "12_recovery_scatter.png")

# ================================================================ C. Resource efficiency
out("## C. Resource efficiency (Post-Pandemic, 2023-2024)\n")
post = p[p.pandemic_phase == "Post-Pandemic"].groupby("system_id")[
    ["health_spend_per_capita_usd", "beds_per_1000", "ed_4hr_pct", "elective_wait_weeks",
     "readmission_30d_pct", "avg_length_of_stay_days"]].mean()
wpost = wf[wf.survey_year.isin([2023, 2024])].groupby("system_id")[["doctors_per_1000", "nurses_per_1000"]].mean()
eff = post.join(wpost).reset_index().merge(regions, on="system_id")
eff["staff_per_1000"] = eff.doctors_per_1000 + eff.nurses_per_1000

INPUTS = ["health_spend_per_capita_usd", "staff_per_1000", "beds_per_1000"]
# outputs must be 'more is better' and positive for DEA
eff["out_ed4hr"] = eff.ed_4hr_pct
eff["out_inv_wait"] = 1 / eff.elective_wait_weeks
eff["out_inv_readmit"] = 1 / eff.readmission_30d_pct
eff["out_inv_los"] = 1 / eff.avg_length_of_stay_days
OUTPUTS = ["out_ed4hr", "out_inv_wait", "out_inv_readmit", "out_inv_los"]
out("C1. Data Envelopment Analysis, output-oriented, variable returns to scale (BCC), 212 regions. "
    f"Inputs: {INPUTS}. Outputs: ED 4-hour %, 1/elective wait, 1/readmission %, 1/length of stay. "
    "Score 1.00 = on the frontier; 0.80 = could deliver 25% more of every output with the same inputs.\n")


def dea_output_vrs(X, Y):
    n = X.shape[0]
    scores = np.empty(n)
    for o in range(n):
        c = np.r_[-1.0, np.zeros(n)]                       # maximise phi
        A_in = np.c_[np.zeros(X.shape[1]), X.T]            # sum lambda x <= x_o
        A_out = np.c_[Y[o][:, None], -Y.T]                 # phi y_o - sum lambda y <= 0
        A_ub = np.r_[A_in, A_out]
        b_ub = np.r_[X[o], np.zeros(Y.shape[1])]
        A_eq = np.r_[0.0, np.ones(n)][None, :]
        res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[1.0],
                      bounds=[(1, None)] + [(0, None)] * n, method="highs")
        scores[o] = 1 / res.x[0]
    return scores


eff["dea_score"] = dea_output_vrs(eff[INPUTS].to_numpy(float), eff[OUTPUTS].to_numpy(float))
out(f"Regions on the frontier: {(eff.dea_score > 0.999).sum()} of 212; median score {eff.dea_score.median():.2f}\n")

# C2. regression residual: outcome composite vs resources, controlling for income group
OUT_Z = {"ed_4hr_pct": +1, "elective_wait_weeks": -1, "readmission_30d_pct": -1, "avg_length_of_stay_days": -1}
eff["outcome_score"] = pd.DataFrame({k: s * (eff[k] - eff[k].mean()) / eff[k].std() for k, s in OUT_Z.items()}).mean(axis=1)
Xr = pd.get_dummies(eff.income_group, drop_first=True, dtype=float)
for c in INPUTS:
    Xr[f"log_{c}"] = np.log(eff[c])
Xr.insert(0, "const", 1.0)
beta, *_ = np.linalg.lstsq(Xr.to_numpy(), eff.outcome_score.to_numpy(), rcond=None)
eff["outcome_expected"] = Xr.to_numpy() @ beta
eff["efficiency_residual"] = eff.outcome_score - eff.outcome_expected
r2 = r2_score(eff.outcome_score, eff.outcome_expected)
out(f"C2. Regression residual: outcome score (z-mean of ED 4hr +, wait -, readmission -, LOS -) regressed on "
    f"log spend, log staff, log beds and income-group dummies (R^2 = {r2:.2f}). Residual > 0 = better outcomes "
    "than resources and income level predict.\n")
out("Coefficients: " + ", ".join(f"{n} {b:+.3f}" for n, b in zip(Xr.columns, beta)) + "\n")

eff_c = eff.groupby(["country_name", "income_group"]).agg(
    spend=("health_spend_per_capita_usd", "mean"), staff=("staff_per_1000", "mean"),
    outcome_score=("outcome_score", "mean"), dea_score=("dea_score", "mean"),
    efficiency_residual=("efficiency_residual", "mean")).reset_index()
rho = spearmanr(eff_c.dea_score, eff_c.efficiency_residual).statistic
eff_c = eff_c.sort_values("efficiency_residual", ascending=False)
out(f"Country efficiency (Post-Pandemic). Agreement between DEA and residual rankings: Spearman rho = {rho:.2f}\n")
table(eff_c.set_index("country_name"), "{:.2f}")

fig, ax = plt.subplots(figsize=(9, 6))
for g, d in eff_c.groupby("income_group"):
    ax.scatter(d.spend, d.outcome_score, s=40, label=g)
for _, r in eff_c.iterrows():
    ax.annotate(r.country_name, (r.spend, r.outcome_score), fontsize=6.5, xytext=(3, 2), textcoords="offset points")
ax.set_xscale("log"); ax.set_xlabel("Health spend per person, USD (log scale, 2023-24)")
ax.set_ylabel("Outcome score (z; higher = better)"); ax.set_title("Outcomes vs spending, Post-Pandemic"); ax.legend(fontsize=8)
save(fig, "13_efficiency_spend_vs_outcome.png")

# ================================================================ D. Drivers
out("## D. Drivers of elective waits and length of stay\n")
annual = p.groupby(["system_id", "country_id", "year"])[
    ["elective_wait_weeks", "avg_length_of_stay_days", "health_spend_per_capita_usd", "beds_per_1000",
     "icu_occupancy_pct"]].mean().reset_index()
panel = annual.merge(wf.rename(columns={"survey_year": "year"})[
    ["system_id", "year", "doctors_per_1000", "nurses_per_1000", "vacancy_rate_pct", "burnout_index",
     "international_recruit_pct"]], on=["system_id", "year"]).merge(cty[["country_id", "income_group"]], on="country_id")
panel["log_spend"] = np.log(panel.health_spend_per_capita_usd)
DRIVERS = ["log_spend", "doctors_per_1000", "nurses_per_1000", "vacancy_rate_pct", "burnout_index",
           "international_recruit_pct", "beds_per_1000"]
out(f"Panel: {len(panel)} region-years (212 regions x 7 years); quarterly performance averaged to the calendar "
    "year and joined to that year's staff survey. Drivers: " + ", ".join(DRIVERS) + ".\n")
out("Driver correlations (Pearson, region-years):\n")
table(panel[DRIVERS].corr(), "{:.2f}")


def ols_cluster(y, X, groups):
    X = np.asarray(X, float); y = np.asarray(y, float)
    XtX_inv = np.linalg.pinv(X.T @ X)
    b = XtX_inv @ X.T @ y
    u = y - X @ b
    meat = sum(np.outer(X[g].T @ u[g], X[g].T @ u[g]) for g in [groups == k for k in np.unique(groups)])
    G, n, k = len(np.unique(groups)), len(y), X.shape[1]
    V = XtX_inv @ meat @ XtX_inv * (G / (G - 1)) * ((n - 1) / (n - k))
    return b, np.sqrt(np.diag(V)), 1 - (u ** 2).sum() / ((y - y.mean()) ** 2).sum()


drv_tables = {}
for target in ["elective_wait_weeks", "avg_length_of_stay_days"]:
    out(f"### Target: {target}\n")
    # D1 pooled OLS, standardised drivers, year + income controls, SEs clustered by country
    Z = panel[DRIVERS].apply(lambda s: (s - s.mean()) / s.std())
    ctrl = pd.get_dummies(panel[["year", "income_group"]].astype(str), drop_first=True, dtype=float)
    X = pd.concat([pd.Series(1.0, index=panel.index, name="const"), Z, ctrl], axis=1)
    b, se, r2p = ols_cluster(panel[target], X, panel.country_id.to_numpy())
    pooled = pd.DataFrame({"coef_per_1sd": b, "ci95_low": b - 1.96 * se, "ci95_high": b + 1.96 * se},
                          index=X.columns).loc[DRIVERS]
    # D2 within-region (fixed effects): demean by region, year dummies, SEs clustered by country
    dm = lambda df: df - df.groupby(panel.system_id).transform("mean")
    yrs = pd.get_dummies(panel.year.astype(str), drop_first=True, dtype=float)
    Zw = dm(panel[DRIVERS])
    Zw = Zw / Zw.std()                     # per 1 WITHIN-region SD (realistic year-to-year movement)
    Xfe = pd.concat([Zw, dm(yrs)], axis=1)
    bfe, sefe, r2fe = ols_cluster(dm(panel[[target]])[target], Xfe, panel.country_id.to_numpy())
    within = pd.DataFrame({"fe_coef_per_1sd": bfe, "fe_ci95_low": bfe - 1.96 * sefe, "fe_ci95_high": bfe + 1.96 * sefe},
                          index=Xfe.columns).loc[DRIVERS]
    # D3 random forest, leave-countries-out CV, permutation importance on held-out folds
    Xrf = panel[DRIVERS + ["year"]].assign(income=panel.income_group.astype("category").cat.codes)
    yrf = panel[target].to_numpy()
    preds = np.empty(len(yrf)); imps = []
    for tr, te in GroupKFold(5).split(Xrf, yrf, panel.country_id):
        rf = RandomForestRegressor(400, min_samples_leaf=5, random_state=RNG, n_jobs=-1).fit(Xrf.iloc[tr], yrf[tr])
        preds[te] = rf.predict(Xrf.iloc[te])
        imps.append(permutation_importance(rf, Xrf.iloc[te], yrf[te], n_repeats=10, random_state=RNG).importances_mean)
    rf_imp = pd.Series(np.mean(imps, axis=0), index=Xrf.columns, name="rf_perm_importance_R2_drop")
    res = pooled.join(within).join(rf_imp)
    drv_tables[target] = res
    out(f"Pooled OLS R^2 = {r2p:.2f} | within-region FE R^2 = {r2fe:.2f} | random forest leave-countries-out "
        f"CV R^2 = {r2_score(yrf, preds):.2f}\n")
    out("Coefficients are the change in the target (its own units) for a 1 SD rise in the driver: pooled = 1 SD "
        "across all region-years; FE = 1 SD of within-region year-to-year movement, using only changes over time "
        "inside each region. CI excluding 0 = statistically distinguishable (SEs clustered by country).\n")
    table(res, "{:.2f}")
    out("RF importance for controls: " + ", ".join(f"{k} {rf_imp[k]:.2f}" for k in ["year", "income"]) + "\n")

# D4 what separates countries that cleared the elective backlog? (country level, n = 32)
wcty = wf.merge(cty[["country_id", "country_name"]], on="country_id")
cf = pd.DataFrame({
    "spend_2023_24": p[p.year >= 2023].groupby("country_name").health_spend_per_capita_usd.mean(),
    "spend_growth_2019_24_pct": 100 * (p[p.year == 2024].groupby("country_name").health_spend_per_capita_usd.mean()
                                       / p[p.year == 2019].groupby("country_name").health_spend_per_capita_usd.mean() - 1),
    "staff_2023_24": wcty[wcty.survey_year >= 2023].assign(s=lambda d: d.doctors_per_1000 + d.nurses_per_1000).groupby("country_name").s.mean(),
    "vacancy_2023_24": wcty[wcty.survey_year >= 2023].groupby("country_name").vacancy_rate_pct.mean(),
    "vacancy_rise_2019_22": wcty[wcty.survey_year == 2022].groupby("country_name").vacancy_rate_pct.mean()
                            - wcty[wcty.survey_year == 2019].groupby("country_name").vacancy_rate_pct.mean(),
    "burnout_fall_2022_24": wcty[wcty.survey_year == 2022].groupby("country_name").burnout_index.mean()
                            - wcty[wcty.survey_year == 2024].groupby("country_name").burnout_index.mean(),
    "beds": p[p.year >= 2023].groupby("country_name").beds_per_1000.mean(),
    "elective_shock_weeks": rec.groupby("country_name").elective_wait_weeks_shock.mean(),
})
cf = cf.join(rec_c.set_index("country_name").elective_wait_weeks_recovery_pct.rename("elective_recovery_pct"))
rows = {}
for c in cf.columns.drop("elective_recovery_pct"):
    a = spearmanr(cf[c], cf.elective_recovery_pct)
    b = spearmanr(cf.drop("United Kingdom")[c], cf.drop("United Kingdom").elective_recovery_pct)
    rows[c] = {"rho_all_32": a.statistic, "p_all_32": a.pvalue, "rho_excl_UK": b.statistic, "p_excl_UK": b.pvalue}
out("### What separates countries that cleared the elective backlog? (country level, Spearman, n = 32)\n")
table(pd.DataFrame(rows).T, "{:.2f}")
out("With 32 countries, |rho| above ~0.35 is needed for p < 0.05; treat these as associations, not causes.\n")

fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
for a, (t, res) in zip(axes, drv_tables.items()):
    yy = np.arange(len(res))
    a.errorbar(res.fe_coef_per_1sd, yy, xerr=[res.fe_coef_per_1sd - res.fe_ci95_low, res.fe_ci95_high - res.fe_coef_per_1sd],
               fmt="o", label="Within-region (FE)")
    a.errorbar(res.coef_per_1sd, yy + 0.2, xerr=[res.coef_per_1sd - res.ci95_low, res.ci95_high - res.coef_per_1sd],
               fmt="s", label="Pooled OLS")
    a.axvline(0, c="grey", lw=0.8); a.set_yticks(yy + 0.1); a.set_yticklabels(res.index)
    a.set_title(f"Drivers of {t}"); a.set_xlabel("Effect of +1 SD driver (target units, 95% CI)")
axes[0].legend(fontsize=8)
save(fig, "14_drivers_coefficients.png")

# ================================================================ E. Waste & capacity lens
out("## E. Waste and capacity lens (Post-Pandemic, 2023-2024)\n")
occ, occ_src = FACTORS["general_bed_occupancy"]
hw, hw_src = FACTORS["hazardous_waste_kg_per_bed_day"]
out("Method (per region): occupied bed-days/yr = beds_per_1000 x population/1000 x 365 x occupancy. "
    "Peer benchmark = MEDIAN region in the same income group (conservative: only above-median regions have a gap, "
    "and they are brought to the middle, not the best). "
    "LOS gap share = max(0, LOS - benchmark LOS) / LOS; releasable bed-days = occupied bed-days x LOS gap share. "
    "Extra patients = releasable bed-days / benchmark LOS. Avoidable readmissions = max(0, readmission % - "
    "benchmark %) x admissions, where admissions = occupied bed-days / LOS; their bed-days = x LOS. "
    "Hazardous waste avoided = releasable bed-days x waste factor.\n")
out("Assumptions (external, not from the dataset):")
for k, (v, s) in FACTORS.items():
    out(f"- {k} = {v}: {s}")
out("- Benchmark LOS treats all bed-days as acute; where long-term care sits in hospital beds (e.g. Japan, "
    "South Korea in reality) the gap is overstated.\n")

w = eff.copy()
w["occupied_bed_days"] = w.beds_per_1000 * w.population_thousands * 365 * occ   # beds/1000 x thousands = beds
w["admissions"] = w.occupied_bed_days / w.avg_length_of_stay_days
w["los_bench"] = w.groupby("income_group").avg_length_of_stay_days.transform("median")
w["readmit_bench"] = w.groupby("income_group").readmission_30d_pct.transform("median")
w["los_gap_share"] = ((w.avg_length_of_stay_days - w.los_bench) / w.avg_length_of_stay_days).clip(lower=0)
w["releasable_bed_days_los"] = w.occupied_bed_days * w.los_gap_share
w["avoidable_readmissions"] = ((w.readmission_30d_pct - w.readmit_bench).clip(lower=0) / 100) * w.admissions
w["releasable_bed_days_readmit"] = w.avoidable_readmissions * w.avg_length_of_stay_days
w["releasable_bed_days"] = w.releasable_bed_days_los + w.releasable_bed_days_readmit
w["extra_patients"] = w.releasable_bed_days / w.los_bench
w["hazardous_waste_t_avoided"] = w.releasable_bed_days * hw / 1000

wc = w.groupby(["country_name", "income_group"]).agg(
    occupied_bed_days_m=("occupied_bed_days", lambda s: s.sum() / 1e6),
    releasable_bed_days_m=("releasable_bed_days", lambda s: s.sum() / 1e6),
    extra_patients_k=("extra_patients", lambda s: s.sum() / 1e3),
    avoidable_readmissions_k=("avoidable_readmissions", lambda s: s.sum() / 1e3),
    hazardous_waste_t=("hazardous_waste_t_avoided", "sum")).reset_index()
wc["releasable_pct"] = 100 * wc.releasable_bed_days_m / wc.occupied_bed_days_m
pop_c = w.groupby("country_name").population_thousands.sum()
wc["releasable_bed_days_per_1000_pop"] = wc.releasable_bed_days_m * 1e6 / (wc.country_name.map(pop_c) * 1e3) * 1000
wc = wc.sort_values("releasable_bed_days_m", ascending=False)
tot = wc[["occupied_bed_days_m", "releasable_bed_days_m", "extra_patients_k", "avoidable_readmissions_k", "hazardous_waste_t"]].sum()
out(f"All 32 countries, per year: {tot.releasable_bed_days_m:.0f}M of {tot.occupied_bed_days_m:.0f}M occupied bed-days "
    f"({100 * tot.releasable_bed_days_m / tot.occupied_bed_days_m:.1f}%) releasable -> capacity for ~{tot.extra_patients_k / 1e3:.1f}M "
    f"more patients, {tot.avoidable_readmissions_k / 1e3:.1f}M avoidable readmissions, ~{tot.hazardous_waste_t / 1e3:.0f}k t "
    "hazardous waste avoided (upper-bound factor).\n")
out("Top 12 countries by releasable bed-days (per year):\n")
table(wc.head(12).set_index("country_name"), "{:.1f}")
out("Top 12 by releasable bed-days per 1,000 population (size-neutral comparison):\n")
table(wc.sort_values("releasable_bed_days_per_1000_pop", ascending=False).head(12).set_index("country_name")[
    ["income_group", "releasable_pct", "releasable_bed_days_per_1000_pop"]], "{:.1f}")
n_gap = (wc.releasable_bed_days_m > 0).sum()
out(f"Countries with at least one region above its income-group median: {n_gap} of 32.\n")
LTC = ["Japan", "South Korea", "China"]
ex = wc[~wc.country_name.isin(LTC)]
sh = 100 * wc[wc.country_name.isin(LTC)].releasable_bed_days_m.sum() / wc.releasable_bed_days_m.sum()
out(f"Concentration: {', '.join(LTC)} hold {sh:.0f}% of releasable bed-days (very long stays + high bed counts, "
    "which in reality partly reflect long-term care in hospital beds). Excluding them: "
    f"{ex.releasable_bed_days_m.sum():.0f}M of {ex.occupied_bed_days_m.sum():.0f}M bed-days "
    f"({100 * ex.releasable_bed_days_m.sum() / ex.occupied_bed_days_m.sum():.1f}%) -> ~{ex.extra_patients_k.sum() / 1e3:.1f}M "
    f"more patients, {ex.avoidable_readmissions_k.sum() / 1e3:.2f}M avoidable readmissions, "
    f"~{ex.hazardous_waste_t.sum() / 1e3:.0f}k t hazardous waste.\n")
uk_w = wc[wc.country_name == "United Kingdom"].iloc[0]
out(f"United Kingdom: {uk_w.releasable_bed_days_m:.2f}M releasable bed-days/yr ({uk_w.releasable_pct:.1f}% of occupied), "
    f"~{uk_w.extra_patients_k:.0f}k extra patients, {uk_w.avoidable_readmissions_k:.0f}k avoidable readmissions, "
    f"~{uk_w.hazardous_waste_t:,.0f} t hazardous waste.\n")

fig, ax = plt.subplots(figsize=(9, 6))
top = wc.head(15).iloc[::-1]
ax.barh(top.country_name, top.releasable_bed_days_m, color="#55A868")
for i, (v, pct) in enumerate(zip(top.releasable_bed_days_m, top.releasable_pct)):
    ax.text(v, i, f" {pct:.0f}%", va="center", fontsize=7)
ax.set_xlabel("Releasable bed-days per year (millions); label = % of occupied bed-days")
ax.set_title("Capacity releasable by closing LOS and readmission gaps to the income-group median")
save(fig, "15_releasable_bed_days.png")

# ================================================================ exports for Power BI
region_scores = (rec[["system_id", "recovery_pct", "recovery_class", "archetype"] + rec_cols]
                 .merge(eff[["system_id", "dea_score", "outcome_score", "efficiency_residual", "staff_per_1000"]], on="system_id")
                 .merge(w[["system_id", "occupied_bed_days", "releasable_bed_days", "extra_patients",
                           "avoidable_readmissions", "hazardous_waste_t_avoided"]], on="system_id"))
region_scores.to_csv(PBI / "region_scores.csv", index=False)
p[["perf_id", "system_id", "country_id", "date_id", "csi"]].to_csv(PBI / "csi_region_quarter.csv", index=False)
(csi_phase.reset_index().merge(rec_c[["country_name", "recovery_pct", "recovery_class"]], on="country_name")
          .merge(eff_c, on="country_name").merge(wc.drop(columns="income_group"), on="country_name")
          .merge(country[["country_name", "country_id"]], on="country_name")
          .to_csv(PBI / "country_scores.csv", index=False))
for t, res in drv_tables.items():
    res.to_csv(PBI / f"drivers_{t}.csv")

(ROOT / "outputs" / "findings_models.md").write_text("\n".join(lines), encoding="utf-8")
print(f"\nSaved to {ROOT / 'outputs'}")
