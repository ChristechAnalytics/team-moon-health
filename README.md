# Team Moon: Health Capacity Navigator

10Alytics 2026 Datathon, Health track. Synthetic data, simulated for the challenge. It is not real-world evidence.

## Run it

```bash
pip install pandas matplotlib scipy scikit-learn streamlit plotly fpdf2
python src/explore.py          # first-pass analysis  -> outputs/findings_exploration.md
python src/models.py           # models               -> outputs/findings_models.md, outputs/powerbi/*.csv
streamlit run app/Home.py      # platform             -> http://localhost:8501
```

Run `src/models.py` before the app. The app reads its outputs.

**Links to a country:** the focus country is saved in the page address, so a refresh keeps it and links can be shared. Use the ISO3 code or the country name, for example `http://localhost:8501/?country=KEN` or `http://localhost:8501/Resource_Planner?country=DEU`.

## Structure

| Path | What it does |
|---|---|
| `10alytics_resources/` | Files provided by 10Alytics: challenge brief, data dictionary and the 5 dataset CSVs |
| `src/explore.py` | Data checks and the brief's five analysis areas |
| `src/models.py` | Capacity Strain Index, recovery classification, efficiency (DEA + regression), drivers, waste lens |
| `app/core.py` | Shared data loading, forecasts, the simulated supply engine and priority scoring |
| `app/Home.py` | Executive overview: headline findings and recommendation |
| `app/pages/1_Capacity_Strain.py` | Strain map, rankings and 4-quarter regional projections |
| `app/pages/2_Recovery.py` | Who cleared the backlog; focus country vs EU and Nordics |
| `app/pages/3_Efficiency_and_Drivers.py` | Outcomes per dollar and per staff member; driver models; what predicts recovery |
| `app/pages/4_Resource_Planner.py` | What's short, what's needed and what to do first; demand-surge scenario; CSV export |
| `app/pages/5_Board_Report.py` | One-click PDF board report |
| `outputs/powerbi/` | Model scores for the Power BI dashboard |

## Honesty notes
- The supply inventory (stock, usage rates, lead times, shelf life) is **simulated**. It demonstrates how the platform would work once connected to real stock systems.
- Two external assumptions are used: 85% general bed occupancy, and WHO's 0.5 kg of hazardous waste per bed-day (2018). Both are labelled wherever they are used.
