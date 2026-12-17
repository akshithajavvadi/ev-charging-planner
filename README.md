# EV Adoption and Public Charging Infrastructure Planning

[🚀 **Try the Live EV Charging Planner App**](https://ev-charging-planner.streamlit.app)

How many public EV chargers will the world need by 2035, and where first? This project answers that with a scenario analysis built in **Python, SQL, Tableau and Streamlit**, using the IEA Global EV Outlook 2026 data.

![Regional priorities in the planner app](images/app_regional_priorities.png)

## Key findings

- **167.4 M EVs** were in use worldwide in 2025 (32.9 M sold that year). Projected stock in 2035: **693 M (CPS)** to **806 M (STEPS)**, all vehicle modes.
- World ratio in 2025: **10.98 EVs per public charging point**, in line with the roughly 11 reported for the IEA's 2026 outlook.
- Keeping that ratio would need about **17.6 M (CPS) to 18.1 M (STEPS) extra public points by 2035**. Across targets of 8, 11 and 15 EVs per point the range is **about 6 M to 35 M**.
- **The priority region depends on the target.** Under CPS, China ranks first at 8 EVs per point; Europe ranks first at 11 and 15.
- **Pareto:** Europe and China account for about **83%** of the estimated additional points (CPS, 11 EVs per point).
- **India** shows no extra need at 11 or 15 (projected 7.1 EVs per point), which may reflect optimistic charger projections in the source scenario.
- **Car EV sales share, 2025:** Norway 97%, Denmark 71%, Nepal 68%, China 53%.
- A **46-country benchmark** splits countries into Leading (9), Mature (11), Emerging (9) and Lagging (17) using the group medians.

## Method

```
required points   = ceil( 2035 EV stock / target EVs-per-point )
additional points = max( required - projected points, 0 )
```

Targets of 8, 11 and 15 EVs per point are **illustrative scenarios, not official standards**. 11 matches the 2025 world ratio. Regional totals exclude the World aggregate; priority ranks are dense (ties share a rank).

## Data validation

My first charts looked plausible but were wrong. I found 7 defects by recomputing from the source data and fixed all of them:

| # | Defect | Evidence | Fix |
|---|---|---|---|
| 1 | EV total counted together with its BEV/PHEV/FCEV parts | 2025 stock 335 M vs 167 M | Use the EV total only |
| 2 | World, regions and countries summed together | Totals 3x to 6x too high | World rows, or countries only |
| 3 | Sales and stock added into one series | Cars 96 M = 75 M + 21 M | Separate panels |
| 4 | Shares summed across vehicle modes | China 300 vs 53% | Cars only |
| 5 | Powertrain chart showed the total, not the split | No BEV/PHEV lines | BEV, PHEV, FCEV |
| 6 | `round()` in the notebook vs `ceil()` in the app | 17 of 48 rows off by 1 | `ceil()` everywhere |
| 7 | Targets and World stacked in one chart | Targets 11 and 15 added | One target, no World |

Checks that keep it honest: `scripts/validation_checks.py` (13 checks), the app's **Quality checks** tab (10 checks every time it loads) and `tests/` (6 unit tests, including one that fails if `ceil` is replaced by `round`). These test calculation logic and internal consistency; they cannot prove the charger counts in the source data are true in the real world.

## Run it

```bash
pip install -r requirements.txt

streamlit run app.py

# Install pytest to run the unit tests
pip install pytest
python -m pytest tests/ -v

# Run data validation
python scripts/validation_checks.py
## Repository layout

```
app.py                    Streamlit planner (scenario, target, ranking, sensitivity, Pareto, quality checks)
planning_helpers.py       Calculations used by the app, testable without Streamlit
data/                     Cleaned IEA data and the planning results used by the app
notebooks/                Market analysis (Q1 to Q5), benchmark, charging estimates
sql/                      Corrected aggregation queries
tests/  scripts/          Unit tests and validation script
station_assessment/       Data-quality script for local charging-station listings
images/                   Tableau and app screenshots
```

## Tableau dashboards

![EV market overview](images/tableau_market_overview.png)
![EV adoption and market analysis](images/tableau_adoption_dashboard.png)

## Local pilot: Visakhapatnam charging stations

I tried to build a "stations within 5 km" lookup. The data was not good enough, so I measured why instead of shipping it: 92 listings from a single directory, none verified as operating, only 6 with coordinates, and where two location sources existed they disagreed by 0.6 to 3.2 km in all 5 cases checked. The raw listings are not included; `station_assessment/station_data_quality.py` reproduces the checks on a listings file. A locator needs a complete, verified station dataset first.

## Limitations

Targets are illustrative; CPS and STEPS are scenarios, not forecasts; an estimated gap is not proof of a shortage; early-2026 monthly data is not in the annual dataset.

## Data source

IEA (2026), *Global EV Outlook 2026*, IEA, Paris, https://www.iea.org/reports/global-ev-outlook-2026, Licence: CC BY 4.0. The data was cleaned and reshaped for this project; the IEA does not endorse the analysis.

## How it was built

This was a project at GITAM University. The Streamlit app and parts of the code were built with AI assistance; every calculation was independently validated against the source data, as described above.


