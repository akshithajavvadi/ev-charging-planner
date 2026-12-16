"""
validation_checks.py : independent recomputation of the project's key numbers.

Run from the repository root:  python scripts/validation_checks.py
Reads these files from the data/ folder:
    cleaned_EV_data.csv
    EV_charging_planning_results.csv
    EV_charging_target_comparison_CORRECTED.csv
    EV_charging_regional_priorities_CORRECTED.csv   (optional but recommended)

    python validation_checks.py

It prints a PASS / FAIL table and saves validation_report.csv.
What it checks: code logic and internal consistency of the data. What it CANNOT check: whether the
charging-point counts in the source data are true in the real world.
"""
import math
import os
from pathlib import Path
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"

TARGETS = [8, 11, 15]
T = "Target (EVs per public point)"
results = []


def check(name, passed, detail=""):
    results.append({"Check": name, "Result": "PASS" if passed else "FAIL", "Detail": detail})


raw = pd.read_csv(DATA / "cleaned_EV_data.csv")

# ---- 1. Data integrity ------------------------------------------------------------------
keys = ["region_country", "category", "parameter", "mode", "powertrain", "year"]
check("No duplicate records in cleaned_EV_data.csv", raw.duplicated(keys).sum() == 0,
      f"{raw.duplicated(keys).sum()} duplicates in {len(raw):,} rows")

# ---- 2. Global figures use World rows and the EV total only -----------------------------
h = raw[(raw.category == "Historical") & (raw.year == 2025)]
w_stock = h[(h.parameter == "EV stock") & (h.region_country == "World") & (h.powertrain == "EV")].value.sum()
naive = h[h.parameter == "EV stock"].value.sum()
check("World EV stock 2025 (all modes) = 167.42M", abs(w_stock - 167_420_000) < 1, f"{w_stock:,.0f}")
check("Naive sum of all rows would overcount (defect #2)", naive > 3 * w_stock,
      f"naive {naive:,.0f} vs World {w_stock:,.0f} = {naive / w_stock:.1f}x")

parts = h[(h.parameter == "EV stock") & (h.region_country == "World") &
          (h.powertrain.isin(["BEV", "PHEV", "FCEV"]))].value.sum()
check("BEV+PHEV+FCEV vs EV total within 1% (source-data note)", abs(parts - w_stock) / w_stock < 0.01,
      f"parts {parts:,.0f} vs total {w_stock:,.0f} ({(parts - w_stock) / w_stock * 100:.2f}%)")

# ---- 3. Shares are compared within one mode (Cars) --------------------------------------
c = h[(h["mode"] == "Cars") & (h.powertrain == "EV") & (h.parameter == "EV sales share") &
      (h["Aggregate group"].isin(["Other", "Projection_country"]))]
top = c.sort_values(["value", "region_country"], ascending=[False, True]).head(3)
check("Top-3 car EV sales share 2025 = Norway, Denmark, Nepal",
      list(top.region_country) == ["Norway", "Denmark", "Nepal"], ", ".join(f"{r} {v:.0f}%" for r, v in zip(top.region_country, top.value)))

# ---- 4. Charging model: recompute the 2035 stock used by the planning file --------------
stock = raw[(raw.parameter == "EV stock") & (raw.year == 2035) & (raw["mode"].isin(["Cars", "Vans"])) &
            (raw.powertrain == "EV") & (raw.category.isin(["Projection-CPS", "Projection-STEPS"]))]
stock = stock.groupby(["region_country", "category"]).value.sum()
stock.index = pd.MultiIndex.from_tuples(
    [(r, "CPS" if cat == "Projection-CPS" else "STEPS") for r, cat in stock.index], names=["Region", "Scenario"])

plan = pd.read_csv(DATA / "EV_charging_planning_results.csv").set_index(["Region", "Scenario"])
common = plan.index.intersection(stock.index)
diff = (plan.loc[common, "2035 EV LDV stock (projected)"] - stock.loc[common]).abs().max()
check("2035 EV LDV stock in planning CSV = Cars+Vans EV stock in cleaned data",
      len(common) == len(plan) and diff < 1, f"{len(common)}/{len(plan)} region-scenario pairs, max diff {diff:.1f}")

# ---- 5. Charging model: recompute the target table with ceil() --------------------------
rows = []
for (reg, sc), r in plan.iterrows():
    for tg in TARGETS:
        req = math.ceil(r["2035 EV LDV stock (projected)"] / tg)
        proj = r["2035 public points (projected)"]
        gap = max(0, req - proj)
        rows.append({"Region": reg, "Scenario": sc, T: tg, "req": req, "gap": gap,
                     "pct": round(gap / proj * 100, 2) if proj > 0 else None})
mine = pd.DataFrame(rows)

tc = pd.read_csv(DATA / "EV_charging_target_comparison_CORRECTED.csv")
m = tc.merge(mine, on=["Region", "Scenario", T])
check("Target table: 54 rows present", len(tc) == 54 and len(m) == 54, f"{len(tc)} rows, {len(m)} matched")
check("Points required matches ceil(stock / target) in all rows", (m["Points required"] == m["req"]).all(),
      f"{(m['Points required'] != m['req']).sum()} mismatches")
check("Additional points matches max(required - projected, 0)",
      (m["Additional points required"].round() == m["gap"].round()).all(),
      f"{(m['Additional points required'].round() != m['gap'].round()).sum()} mismatches")
check("Gap % matches additional / projected x 100",
      ((m["Gap (% of projected points)"] - m["pct"]).abs() < 0.011).all(), "")

# ---- 6. Regional priorities: World excluded, dense ranks --------------------------------
if os.path.exists(DATA / "EV_charging_regional_priorities_CORRECTED.csv"):
    rp = pd.read_csv(DATA / "EV_charging_regional_priorities_CORRECTED.csv")
    check("Regional priorities exclude World", "World" not in set(rp.Region), f"{len(rp)} rows")
    exp = rp.groupby(["Scenario", T])["Additional points required"].rank(method="dense", ascending=False).astype(int)
    check("Priority ranks are dense (ties share a rank)", (exp == rp["Priority rank"]).all(), "")
    sums = rp.groupby(T)["Additional points required"].sum()
    check("Target-11 regional total (CPS+STEPS) = 33,805,916 (Tableau cross-check)",
          int(sums.loc[11]) == 33_805_916, f"{int(sums.loc[11]):,}")

report = pd.DataFrame(results)
pd.set_option("display.width", 200, "display.max_colwidth", 90)
print(report.to_string(index=False))
print(f"\n{(report.Result == 'PASS').sum()} of {len(report)} checks passed")
report.to_csv("validation_report.csv", index=False)
