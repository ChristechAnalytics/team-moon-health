# First-pass exploration: findings

_Synthetic data: simulated for the 10Alytics training challenge, not real-world evidence._

## 1. Data quality checks

- country: 32 rows (expected 32) | PK unique: True | nulls: 0
- date: 28 rows (expected 28) | PK unique: True | nulls: 0
- health_system: 212 rows (expected 212) | PK unique: True | nulls: 0
- health_performance: 5936 rows (expected 5936) | PK unique: True | nulls: 0
- workforce: 1484 rows (expected 1484) | PK unique: True | nulls: 0
- health_performance orphan keys: {'system_id': np.int64(0), 'country_id': np.int64(0), 'date_id': np.int64(0)} | fact country != region country: 0
- workforce orphan keys: {'system_id': np.int64(0), 'country_id': np.int64(0), 'date_id': np.int64(0)} | fact country != region country: 0
- health_performance duplicate region-quarter rows: 0
- workforce date_id always Q4: True

Value ranges (health_performance):

```
                                 min    mean      max
beds_per_1000                   0.24    3.75    14.60
icu_occupancy_pct              42.80   75.01    94.20
ed_4hr_pct                     31.80   74.36    92.60
elective_wait_weeks             4.20   12.37    45.20
excess_mortality_per_100k     -15.50   11.34   100.10
mortality_per_1000              4.53    8.67    14.64
readmission_30d_pct             7.80   13.24    21.20
avg_length_of_stay_days         3.40    7.33    21.70
cardiovascular_prevalence_pct   1.72    9.02    14.45
diabetes_prevalence_pct         1.15    7.34    21.77
cancer_incidence_per_100k      34.90  545.89   895.70
respiratory_illness_pct         3.76    9.35    14.69
health_spend_per_capita_usd    23.00 4761.48 13988.00
```

Value ranges (workforce):

```
                            min  mean   max
doctors_per_1000           0.05  3.05  6.17
nurses_per_1000            0.54  9.10 21.06
vacancy_rate_pct           2.80  8.62 25.60
burnout_index             48.10 65.20 86.20
international_recruit_pct  0.30 15.94 51.50
```

## 2. Pandemic shock in acute care

ICU occupancy, Pre-Pandemic -> Acute (all countries, equal weight): 71.2% -> 81.3% (+10.2 pp; range 0.5 to 19.9 pp)

Largest and smallest ICU rises (pp):

```
              change_pp
country_name           
Egypt              19.9
Nigeria            18.4
Netherlands        17.0
Ethiopia           17.0
Rwanda             16.3
South Korea         4.4
Japan               3.9
China               3.5
New Zealand         3.2
Australia           0.5
```

ED 4-hour performance trough: 2022 Q3 at 62.9% (Pre-Pandemic mean 79.6%; drop -16.7 pp). Latest (2024 Q4): 70.5%

Respiratory illness: Pre-Pandemic mean 8.68%, peak 10.96% in 2021 Q1. First quarter back within the 2018-19 quarter-to-quarter range (±0.07 pp) of baseline: 2023 Q1

Acute-care metrics by phase (country-equal weights):

```
                icu_occupancy_pct  ed_4hr_pct  respiratory_illness_pct
pandemic_phase                                                        
Pre-Pandemic                71.16       79.58                     8.68
Acute Pandemic              81.32       75.79                    10.46
Recovery                    75.20       63.26                     9.18
Post-Pandemic               71.01       68.47                     8.65
```

## 3. Elective backlog and recovery

Elective wait, 2019 -> 2021 (country mean): 9.4 -> 17.7 weeks (+8.3); change median 7.8, sd 4.2, range 1.2 to 21.6

- Countries within ±1 week(s) of the median change: 6 of 32
- Countries within ±2 week(s) of the median change: 13 of 32

Change in elective wait 2019->2021 (weeks), sorted:

```
year            2019  2021  change
country_name                      
France           9.8  31.4    21.6
Netherlands      9.1  22.8    13.7
Germany          8.8  22.3    13.5
South Africa    14.6  28.0    13.4
Türkiye         10.7  23.6    12.9
Malawi          10.6  22.1    11.5
Italy           10.1  21.4    11.2
Brazil          12.9  23.6    10.7
India           10.4  21.1    10.7
Ethiopia        11.4  21.9    10.5
Kenya           10.6  20.7    10.1
Ireland          7.7  17.4     9.7
Uganda          11.2  20.8     9.6
Mexico          10.1  18.6     8.5
Spain            9.2  17.7     8.5
Canada           6.7  14.7     8.0
Nigeria         11.2  18.8     7.6
Switzerland      8.4  15.8     7.4
Austria          8.3  15.6     7.3
Denmark          8.8  15.5     6.7
United Kingdom   7.8  13.8     6.0
Egypt            7.3  13.4     6.0
Sweden           8.9  14.9     6.0
United States    5.8  11.6     5.8
Norway           7.8  13.4     5.7
Rwanda           8.3  13.6     5.3
Finland          8.5  13.1     4.6
Australia        8.5  11.8     3.3
China           10.1  12.9     2.8
South Korea     12.7  15.3     2.6
Japan            9.3  11.6     2.3
New Zealand      6.3   7.5     1.2
```

Elective wait (weeks) after 2021, Nordics + Germany, every 2nd quarter:

```
country_name  Denmark  Finland  Germany  Norway  Sweden
year_quarter                                           
2021 Q1          16.3     13.4     24.2    14.4    16.4
2021 Q3          16.0     13.1     23.6    13.2    14.3
2022 Q1          11.8     10.8     14.6    10.4    11.8
2022 Q3           9.5      8.7      9.6     8.8     9.0
2023 Q1           9.3      8.8      9.3     8.3     9.7
2023 Q3           9.1      8.9      9.2     7.6     9.3
2024 Q1           9.1      8.5      9.0     8.5     9.3
2024 Q3           9.1      8.9      8.6     8.0     8.9
```

UK elective wait vs 2019 and EU (weeks):

```
       UK  EU average (10)  UK minus EU  UK vs own 2019
year                                                   
2018  7.7              8.9         -1.2            -0.0
2019  7.8              8.9         -1.1             0.0
2020 11.9             13.4         -1.5             4.1
2021 13.8             19.2         -5.4             6.0
2022 15.1             14.9          0.2             7.3
2023 15.8             12.6          3.2             8.0
2024 15.5             11.5          4.0             7.7
```

## 4. Health spending

Whole-period average spend per person: UK $4,781 vs EU $5,537 (UK -13.7%). UK rank among 11 (UK + 10 EU): 9

```
        UK  EU average (10)  UK minus EU
year                                    
2018 4,295            4,975         -680
2019 4,437            5,157         -720
2020 4,605            5,336         -731
2021 4,773            5,519         -746
2022 4,925            5,729         -804
2023 5,126            5,918         -792
2024 5,307            6,126         -820
```

## 5. Workforce under strain

Burnout index by year (country mean); peak 2022 at 72.1:

```
             burnout_index
survey_year               
2018                  58.0
2019                  60.0
2020                  65.3
2021                  68.9
2022                  72.1
2023                  67.4
2024                  63.4
```

Vacancy vs burnout, all 1,484 region-years: Pearson r = 0.58, slope ≈ 1.17 burnout pts per 1 pp vacancy; within-country (country-demeaned) r = 0.73

UK vs EU vacancy rate (%):

```
              UK  EU average (10)  UK minus EU
survey_year                                   
2018         9.2              6.3          2.9
2019         9.9              6.5          3.4
2020        12.2              7.6          4.6
2021        14.7              9.0          5.7
2022        16.7              9.7          7.0
2023        14.4              8.5          5.9
2024        13.6              7.2          6.4
```

Burnout change 2022->2024: UK -4.2 vs other high-income countries mean -8.8 (range -12.3 to -7.1)

## 6. Long-running disease trends

cardiovascular_prevalence_pct by WHO region (2018 vs 2024, change):

```
                              2018  2024  change
who_region                                      
African Region                2.59  3.43    0.84
Eastern Mediterranean Region  6.06  6.86    0.79
European Region              10.17 11.08    0.90
Region of the Americas        7.34  8.21    0.87
South-East Asia Region        4.45  5.60    1.15
Western Pacific Region        8.76  9.59    0.83
```

diabetes_prevalence_pct by WHO region (2018 vs 2024, change):

```
                              2018  2024  change
who_region                                      
African Region                4.44  5.18    0.74
Eastern Mediterranean Region 20.82 21.48    0.66
European Region               6.45  7.14    0.69
Region of the Americas       11.08 11.83    0.75
South-East Asia Region        9.72 10.49    0.77
Western Pacific Region        7.37  8.09    0.72
```

Cancer incidence per 100k by income group:

```
income_group  High income  Low income  Lower middle income  Upper middle income
year                                                                           
2018                664.4        77.1                 86.3                239.0
2019                668.4        74.9                 85.8                242.4
2020                672.0        74.0                 87.1                243.9
2021                675.8        71.6                 87.9                246.6
2022                679.9        71.3                 88.4                249.5
2023                683.6        69.6                 89.0                250.9
2024                688.3        68.5                 89.9                254.3
```

Change 2018->2024: High income +23.9, Low income -8.7. Ratio HIC/LIC 2024: 10.1x (recorded incidence reflects diagnostic capacity and older populations, not only true risk)

## 7. Seed for waste lens: length of stay and readmissions

Region-level spread (whole period means):

```
                         min   25%   50%   75%   max
avg_length_of_stay_days 3.86  5.25  6.44  8.33 19.20
readmission_30d_pct     9.09 12.12 13.05 14.44 18.15
beds_per_1000           0.26  2.14  2.85  3.86 13.94
```

Countries with the most excess LOS vs best-quartile peers in the same income group (days per stay):

```
                     income_group  avg_length_of_stay_days  peer_best  excess_days_vs_peer_q1
country_name                                                                                 
South Korea           High income                    17.85       5.55                   12.29
Japan                 High income                    16.16       5.55                   10.61
China         Upper middle income                     9.51       4.64                    4.86
France                High income                     9.00       5.55                    3.45
Germany               High income                     8.87       5.55                    3.32
Spain                 High income                     8.43       5.55                    2.87
Switzerland           High income                     8.40       5.55                    2.85
Austria               High income                     8.33       5.55                    2.78
```

LOS and readmission by phase:

```
                avg_length_of_stay_days  readmission_30d_pct
pandemic_phase                                              
Pre-Pandemic                       6.97                13.29
Acute Pandemic                     6.99                13.20
Recovery                           6.96                13.24
Post-Pandemic                      6.97                13.27
```
