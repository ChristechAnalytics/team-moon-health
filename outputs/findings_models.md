# Models: findings

_Synthetic data: simulated for the 10Alytics training challenge, not real-world evidence._

## A. Capacity Strain Index (CSI)

Method: for every region-quarter, z-score each component against the full 2018-2024 panel (so scores are comparable across time), flip sign so higher = more strain, and average. Components (sign): icu_occupancy_pct (+), ed_4hr_pct (-), elective_wait_weeks (+), readmission_30d_pct (+), beds_per_1000 (-).

CSI by country and phase (higher = more strained), sorted by Post-Pandemic strain:

```
pandemic_phase  Pre-Pandemic  Acute Pandemic  Recovery  Post-Pandemic      peak_phase  post_rank
country_name                                                                                    
Brazil                  0.22            0.82      0.96           0.67        Recovery          1
Ethiopia                0.20            0.98      0.96           0.58  Acute Pandemic          2
Uganda                  0.05            0.67      0.78           0.48        Recovery          3
Kenya                  -0.01            0.76      0.61           0.37  Acute Pandemic          4
Italy                   0.00            0.59      0.69           0.37        Recovery          5
Nigeria                 0.07            0.83      0.69           0.36  Acute Pandemic          6
United Kingdom         -0.18            0.34      0.50           0.32        Recovery          7
China                  -0.12            0.12      0.70           0.30        Recovery          8
Malawi                 -0.12            0.65      0.67           0.28        Recovery          9
Australia              -0.08            0.11      0.50           0.24        Recovery         10
South Africa           -0.20            0.51      0.67           0.24        Recovery         11
Rwanda                 -0.21            0.52      0.62           0.23        Recovery         12
India                  -0.16            0.62      0.65           0.23        Recovery         13
Spain                  -0.16            0.43      0.50           0.19        Recovery         14
Mexico                 -0.18            0.41      0.51           0.16        Recovery         15
France                 -0.39            0.53      0.64           0.14        Recovery         16
Sweden                 -0.14            0.35      0.30           0.10  Acute Pandemic         17
Denmark                -0.15            0.41      0.34           0.07  Acute Pandemic         18
Türkiye                -0.35            0.38      0.38           0.03        Recovery         19
Egypt                  -0.49            0.22      0.20          -0.06  Acute Pandemic         20
Netherlands            -0.49            0.44      0.38          -0.07  Acute Pandemic         21
South Korea            -0.53           -0.19      0.39          -0.09        Recovery         22
Austria                -0.63            0.01      0.24          -0.15        Recovery         23
Ireland                -0.57            0.11      0.17          -0.16        Recovery         24
Switzerland            -0.47            0.05      0.08          -0.18        Recovery         25
Canada                 -0.50            0.10      0.18          -0.20        Recovery         26
New Zealand            -0.43           -0.27      0.04          -0.22        Recovery         27
United States          -0.55           -0.04     -0.00          -0.24        Recovery         28
Norway                 -0.55           -0.13      0.14          -0.27        Recovery         29
Germany                -0.56            0.29      0.01          -0.35  Acute Pandemic         30
Finland                -0.53           -0.15     -0.19          -0.36  Acute Pandemic         31
Japan                  -1.22           -0.94     -0.51          -0.84        Recovery         32
```

All-country CSI by phase: Pre-Pandemic -0.29, Acute Pandemic +0.30, Recovery +0.40, Post-Pandemic +0.07

Sensitivity (Spearman rank correlation of Post-Pandemic country ranking vs full index):

```
                             spearman_rho
without icu_occupancy_pct            0.89
without ed_4hr_pct                   0.79
without elective_wait_weeks          0.87
without readmission_30d_pct          0.92
without beds_per_1000                0.84
```

## B. Recovery classification

Method, per region and metric: baseline = Pre-Pandemic mean (2018 Q1-2020 Q1); shock = worst quarter in Acute + Recovery (2020 Q2-2022 Q4); latest = 2024 mean. Shock depth = worst - baseline (in the 'worse' direction). Recovery % = share of the shock clawed back = (worst - latest) / (worst - baseline). A shock smaller than 3x the region's pre-pandemic quarter-to-quarter SD counts as 'no material shock'. Recovery class is set on the elective backlog (the metric that separates systems): >=90% Recovered, 50-90% Partial, <50% Not recovered. ED and ICU recovery are reported alongside; a composite mean is kept for reference but hides the spread, because ED recovery is ~50% almost everywhere and ICU ~100%.

Regions per class (212 regions), elective backlog vs ED 4-hour:

```
                   elective  ed_4hr
No material shock         3       0
Not recovered            12     102
Partial                 154     110
Recovered                43       0
```

Material-shock share and median recovery % by metric:

```
                                  regions_with_material_shock  median_recovery_pct
elective_wait_weeks_recovery_pct                          209                 72.8
ed_4hr_pct_recovery_pct                                   212                 50.5
icu_occupancy_pct_recovery_pct                            200                102.7
```

Country recovery (mean of region recovery %, capped at 120% per metric in the composite; class from elective):

```
                       income_group  elective_wait_weeks_recovery_pct  ed_4hr_pct_recovery_pct  icu_occupancy_pct_recovery_pct  recovery_pct recovery_class
country_name                                                                                                                                               
United Kingdom          High income                              14.5                     55.2                           103.2          57.3  Not recovered
Uganda                   Low income                              65.3                     45.3                           108.2          72.8        Partial
Rwanda                   Low income                              65.8                     48.7                           108.8          74.4        Partial
Brazil          Upper middle income                              66.2                     37.7                            89.4          60.6        Partial
Austria                 High income                              67.3                     48.7                           102.2          71.9        Partial
Nigeria         Lower middle income                              67.8                     46.3                           102.3          72.1        Partial
Spain                   High income                              69.1                     51.8                           103.8          74.9        Partial
China           Upper middle income                              69.2                     46.6                           109.1          75.7        Partial
Italy                   High income                              69.4                     48.4                           112.6          70.8        Partial
Switzerland             High income                              69.6                     52.6                           107.8          76.3        Partial
Ireland                 High income                              70.0                     52.2                           105.6          75.9        Partial
Ethiopia                 Low income                              70.4                     42.6                           103.7          72.3        Partial
India           Lower middle income                              70.5                     49.0                           108.2          75.8        Partial
Netherlands             High income                              70.6                     47.6                           107.3          75.2        Partial
Kenya           Lower middle income                              70.6                     56.2                            95.8          74.2        Partial
United States           High income                              71.1                     50.2                           107.3          75.9        Partial
Mexico          Upper middle income                              71.9                     54.0                           112.2          78.4        Partial
Canada                  High income                              72.7                     54.3                           100.0          75.3        Partial
South Korea             High income                              72.9                     53.6                           112.0          78.4        Partial
Egypt           Lower middle income                              73.2                     45.8                            96.7          71.9        Partial
France                  High income                              73.2                     50.4                           107.1          76.9        Partial
Australia               High income                              74.1                     47.3                            82.0          62.2        Partial
Malawi                   Low income                              74.3                     49.5                           104.9          76.2        Partial
South Africa    Upper middle income                              74.4                     48.1                           109.6          76.4        Partial
Türkiye         Upper middle income                              79.1                     49.2                           100.5          76.3        Partial
Japan                   High income                              79.6                     45.2                           104.8          74.4        Partial
New Zealand             High income                              81.2                     46.1                           104.1          74.7        Partial
Denmark                 High income                              96.9                     49.8                           101.4          82.5      Recovered
Finland                 High income                              99.3                     56.3                            96.7          83.2      Recovered
Sweden                  High income                             100.2                     46.5                           100.3          81.9      Recovered
Germany                 High income                             101.0                     50.9                            98.8          83.6      Recovered
Norway                  High income                             101.6                     51.2                           102.8          83.4      Recovered
```

Recovery archetypes: k-means on ['elective_wait_weeks_shock', 'elective_wait_weeks_recovery_pct', 'ed_4hr_pct_shock', 'ed_4hr_pct_recovery_pct']; k chosen by silhouette (k=2: 0.20, k=3: 0.21, k=4: 0.25, k=5: 0.28, k=6: 0.28) -> k=6. 209 regions had a material shock on both metrics.

```
           elective_wait_weeks_shock  elective_wait_weeks_recovery_pct  ed_4hr_pct_shock  ed_4hr_pct_recovery_pct  regions                              countries (top 6 by region count)
archetype                                                                                                                                                                                
0                                6.9                              98.6              17.4                     54.6       31         Norway, Finland, Denmark, Sweden, New Zealand, Germany
1                                9.0                              70.4              18.3                     56.4       51    Canada, Spain, Switzerland, United States, Italy, Australia
2                                8.9                              14.5              18.1                     55.2       12                                                 United Kingdom
3                                7.6                              68.3              27.3                     49.2       32           Austria, South Korea, Uganda, Rwanda, China, Ireland
4                                8.2                              76.5              16.9                     39.5       47  United States, Ireland, Australia, Japan, Sweden, New Zealand
5                               17.5                              78.5              18.1                     48.2       36      France, Germany, Netherlands, Italy, South Africa, Malawi
```

## C. Resource efficiency (Post-Pandemic, 2023-2024)

C1. Data Envelopment Analysis, output-oriented, variable returns to scale (BCC), 212 regions. Inputs: ['health_spend_per_capita_usd', 'staff_per_1000', 'beds_per_1000']. Outputs: ED 4-hour %, 1/elective wait, 1/readmission %, 1/length of stay. Score 1.00 = on the frontier; 0.80 = could deliver 25% more of every output with the same inputs.

Regions on the frontier: 48 of 212; median score 0.94

C2. Regression residual: outcome score (z-mean of ED 4hr +, wait -, readmission -, LOS -) regressed on log spend, log staff, log beds and income-group dummies (R^2 = 0.47). Residual > 0 = better outcomes than resources and income level predict.

Coefficients: const -3.151, Low income +1.007, Lower middle income +1.152, Upper middle income +0.562, log_health_spend_per_capita_usd +0.348, log_staff_per_1000 +0.292, log_beds_per_1000 -0.452

Country efficiency (Post-Pandemic). Agreement between DEA and residual rankings: Spearman rho = 0.47

```
                       income_group    spend  staff  outcome_score  dea_score  efficiency_residual
country_name                                                                                      
Türkiye         Upper middle income   471.22   4.78           0.38       0.99                 0.81
Finland                 High income  5717.09  18.43           0.67       0.99                 0.52
New Zealand             High income  4515.53  14.51           0.64       0.99                 0.50
Malawi                   Low income    45.53   0.70          -0.59       1.00                 0.41
Germany                 High income  6731.38  18.64           0.23       0.91                 0.34
Canada                  High income  6304.55  12.86           0.45       0.98                 0.20
South Africa    Upper middle income   670.19   4.95           0.01       0.97                 0.20
India           Lower middle income    69.12   2.82          -0.22       0.97                 0.18
Kenya           Lower middle income    92.34   1.50          -0.28       0.97                 0.16
Norway                  High income 10236.64  24.13           0.58       0.97                 0.15
Spain                   High income  3399.97  10.73           0.06       0.94                 0.14
United States           High income 12633.19  15.22           0.55       0.96                 0.06
Denmark                 High income  7643.11  14.94           0.38       0.96                 0.04
Austria                 High income  6635.34  13.21          -0.21       0.83                 0.02
Japan                   High income  5286.64  15.17          -0.50       0.88                 0.01
Netherlands             High income  6468.36  15.21           0.18       0.94                 0.01
Ireland                 High income  6732.98  17.10           0.28       0.91                -0.02
Rwanda                   Low income    52.94   1.47          -0.46       0.99                -0.04
Egypt           Lower middle income   138.12   2.85          -0.11       1.00                -0.11
Mexico          Upper middle income   659.09   5.41           0.08       1.00                -0.11
Sweden                  High income  7369.39  16.66           0.34       0.94                -0.15
Ethiopia                 Low income    29.12   0.97          -0.55       1.00                -0.18
Uganda                   Low income    38.97   1.58          -0.58       0.97                -0.18
United Kingdom          High income  5216.41  11.84          -0.03       0.94                -0.20
Nigeria         Lower middle income    78.38   1.32          -0.29       0.98                -0.22
Australia               High income  7212.80  16.67          -0.04       0.86                -0.23
China           Upper middle income   615.66   5.05          -0.74       0.91                -0.24
Switzerland             High income 11661.00  22.91           0.13       0.92                -0.24
France                  High income  5822.86  15.67          -0.40       0.91                -0.29
Italy                   High income  3700.16  10.21          -0.39       0.92                -0.30
South Korea             High income  3076.69  10.32          -1.28       0.85                -0.50
Brazil          Upper middle income  1037.00  10.14          -0.47       0.86                -0.66
```

## D. Drivers of elective waits and length of stay

Panel: 1484 region-years (212 regions x 7 years); quarterly performance averaged to the calendar year and joined to that year's staff survey. Drivers: log_spend, doctors_per_1000, nurses_per_1000, vacancy_rate_pct, burnout_index, international_recruit_pct, beds_per_1000.

Driver correlations (Pearson, region-years):

```
                           log_spend  doctors_per_1000  nurses_per_1000  vacancy_rate_pct  burnout_index  international_recruit_pct  beds_per_1000
log_spend                       1.00              0.85             0.84             -0.31           0.11                       0.49           0.39
doctors_per_1000                0.85              1.00             0.72             -0.30           0.10                       0.38           0.29
nurses_per_1000                 0.84              0.72             1.00             -0.27           0.06                       0.63           0.32
vacancy_rate_pct               -0.31             -0.30            -0.27              1.00           0.58                      -0.04          -0.26
burnout_index                   0.11              0.10             0.06              0.58           1.00                       0.12          -0.09
international_recruit_pct       0.49              0.38             0.63             -0.04           0.12                       1.00          -0.20
beds_per_1000                   0.39              0.29             0.32             -0.26          -0.09                      -0.20           1.00
```

### Target: elective_wait_weeks

Pooled OLS R^2 = 0.52 | within-region FE R^2 = 0.69 | random forest leave-countries-out CV R^2 = 0.15

Coefficients are the change in the target (its own units) for a 1 SD rise in the driver: pooled = 1 SD across all region-years; FE = 1 SD of within-region year-to-year movement, using only changes over time inside each region. CI excluding 0 = statistically distinguishable (SEs clustered by country).

```
                           coef_per_1sd  ci95_low  ci95_high  fe_coef_per_1sd  fe_ci95_low  fe_ci95_high  rf_perm_importance_R2_drop
log_spend                         -4.57     -9.69       0.55             0.10        -0.51          0.71                        0.07
doctors_per_1000                  -0.21     -1.31       0.88            -0.02        -0.19          0.15                        0.05
nurses_per_1000                    0.85     -1.12       2.82            -0.15        -0.28         -0.01                        0.00
vacancy_rate_pct                   0.26     -0.56       1.07             0.13        -0.01          0.27                        0.00
burnout_index                     -0.10     -0.84       0.63             0.15        -0.27          0.57                        0.02
international_recruit_pct         -1.26     -2.82       0.30             0.02        -0.05          0.10                        0.03
beds_per_1000                     -0.32     -1.30       0.65             0.25         0.04          0.46                       -0.02
```

RF importance for controls: year 0.59, income 0.00

### Target: avg_length_of_stay_days

Pooled OLS R^2 = 0.87 | within-region FE R^2 = 0.01 | random forest leave-countries-out CV R^2 = 0.68

Coefficients are the change in the target (its own units) for a 1 SD rise in the driver: pooled = 1 SD across all region-years; FE = 1 SD of within-region year-to-year movement, using only changes over time inside each region. CI excluding 0 = statistically distinguishable (SEs clustered by country).

```
                           coef_per_1sd  ci95_low  ci95_high  fe_coef_per_1sd  fe_ci95_low  fe_ci95_high  rf_perm_importance_R2_drop
log_spend                         -4.08     -5.88      -2.27             0.04        -0.02          0.11                        0.01
doctors_per_1000                  -0.87     -1.42      -0.31            -0.00        -0.01          0.01                       -0.04
nurses_per_1000                    0.16     -0.59       0.91             0.00        -0.00          0.01                       -0.14
vacancy_rate_pct                   0.11     -0.13       0.36            -0.01        -0.02          0.01                        0.00
burnout_index                     -0.23     -0.61       0.16             0.02        -0.01          0.04                       -0.00
international_recruit_pct          0.03     -0.58       0.63            -0.00        -0.01          0.00                       -0.10
beds_per_1000                      2.56      2.06       3.06            -0.00        -0.02          0.01                        1.05
```

RF importance for controls: year 0.00, income 0.00

### What separates countries that cleared the elective backlog? (country level, Spearman, n = 32)

```
                          rho_all_32  p_all_32  rho_excl_UK  p_excl_UK
spend_2023_24                   0.37      0.04         0.40       0.03
spend_growth_2019_24_pct       -0.07      0.70        -0.02       0.90
staff_2023_24                   0.44      0.01         0.46       0.01
vacancy_2023_24                -0.28      0.12        -0.21       0.25
vacancy_rise_2019_22           -0.17      0.36        -0.11       0.56
burnout_fall_2022_24            0.15      0.41         0.06       0.73
beds                            0.28      0.12         0.27       0.14
elective_shock_weeks           -0.08      0.67        -0.08       0.67
```

With 32 countries, |rho| above ~0.35 is needed for p < 0.05; treat these as associations, not causes.

## E. Waste and capacity lens (Post-Pandemic, 2023-2024)

Method (per region): occupied bed-days/yr = beds_per_1000 x population/1000 x 365 x occupancy. Peer benchmark = MEDIAN region in the same income group (conservative: only above-median regions have a gap, and they are brought to the middle, not the best). LOS gap share = max(0, LOS - benchmark LOS) / LOS; releasable bed-days = occupied bed-days x LOS gap share. Extra patients = releasable bed-days / benchmark LOS. Avoidable readmissions = max(0, readmission % - benchmark %) x admissions, where admissions = occupied bed-days / LOS; their bed-days = x LOS. Hazardous waste avoided = releasable bed-days x waste factor.

Assumptions (external, not from the dataset):
- general_bed_occupancy = 0.85: Assumed general & acute bed occupancy (common planning level); not in dataset
- hazardous_waste_kg_per_bed_day = 0.5: WHO fact sheet 'Health-care waste' (2018): high-income countries generate on average up to 0.5 kg hazardous waste per hospital bed per day
- Benchmark LOS treats all bed-days as acute; where long-term care sits in hospital beds (e.g. Japan, South Korea in reality) the gap is overstated.

All 32 countries, per year: 1361M of 4384M occupied bed-days (31.0%) releasable -> capacity for ~237.4M more patients, 6.9M avoidable readmissions, ~680k t hazardous waste avoided (upper-bound factor).

Top 12 countries by releasable bed-days (per year):

```
                     income_group  occupied_bed_days_m  releasable_bed_days_m  extra_patients_k  avoidable_readmissions_k  hazardous_waste_t  releasable_pct  releasable_bed_days_per_1000_pop
country_name                                                                                                                                                                                  
China         Upper middle income               1766.1                  875.4          169363.3                    5363.7           437698.4            49.6                             620.5
Japan                 High income                482.7                  267.2           36571.8                      77.6           133601.5            55.4                            2146.2
South Korea           High income                186.8                  113.4           15526.5                     200.7            56720.1            60.7                            2194.2
Germany               High income                186.0                   33.8            4623.3                     102.8            16889.7            18.2                             405.5
France                High income                118.9                   21.0            2879.5                      68.5            10519.1            17.7                             307.6
India         Lower middle income                667.6                   17.5            3279.0                      55.2             8750.9             2.6                              12.2
Italy                 High income                 52.1                    6.5             891.4                     123.5             3256.4            12.5                             110.4
Spain                 High income                 41.5                    5.8             796.4                       8.6             2909.4            14.0                             120.2
Brazil        Upper middle income                133.9                    5.8            1112.6                     263.0             2875.3             4.3                              27.2
Kenya         Lower middle income                 23.5                    3.9             735.1                       9.3             1961.9            16.7                              71.0
Austria               High income                 20.4                    2.3             321.3                       7.9             1173.9            11.5                             258.0
Switzerland           High income                 11.9                    1.6             219.2                      10.1              800.9            13.5                             180.0
```

Top 12 by releasable bed-days per 1,000 population (size-neutral comparison):

```
                     income_group  releasable_pct  releasable_bed_days_per_1000_pop
country_name                                                                       
South Korea           High income            60.7                            2194.2
Japan                 High income            55.4                            2146.2
China         Upper middle income            49.6                             620.5
Germany               High income            18.2                             405.5
France                High income            17.7                             307.6
Austria               High income            11.5                             258.0
Switzerland           High income            13.5                             180.0
Finland               High income            11.7                             127.6
Spain                 High income            14.0                             120.2
Italy                 High income            12.5                             110.4
Kenya         Lower middle income            16.7                              71.0
Brazil        Upper middle income             4.3                              27.2
```

Countries with at least one region above its income-group median: 32 of 32.

Concentration: Japan, South Korea, China hold 92% of releasable bed-days (very long stays + high bed counts, which in reality partly reflect long-term care in hospital beds). Excluding them: 105M of 1949M bed-days (5.4%) -> ~15.9M more patients, 1.29M avoidable readmissions, ~52k t hazardous waste.

United Kingdom: 0.69M releasable bed-days/yr (1.4% of occupied), ~94k extra patients, 32k avoidable readmissions, ~345 t hazardous waste.
