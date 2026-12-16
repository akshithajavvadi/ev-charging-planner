"""
planning_helpers.py : pure-pandas helpers used by the Streamlit app (no Streamlit code in here,
so every function can be tested on its own with test_planning_helpers.py).

Columns expected in the planning CSV:
    Region, Scenario, 2025 EV LDVs per point, 2035 EV LDV stock (projected),
    2035 public points (projected), Points needed to maintain 2025 ratio,
    Additional points vs projection, Additional points vs projection (%)
"""
import math

import pandas as pd

TARGET_OPTIONS = [8, 11, 15]
STOCK = "2035 EV LDV stock (projected)"
PROJECTED = "2035 public points (projected)"

REQUIRED_COLUMNS = [
    "Region",
    "Scenario",
    "2025 EV LDVs per point",
    STOCK,
    PROJECTED,
    "Points needed to maintain 2025 ratio",
    "Additional points vs projection",
    "Additional points vs projection (%)",
]


def is_world(series):
    return series.astype(str).str.strip().str.casefold().eq("world")


def additional_points(frame, target):
    """Required and additional public points for one EVs-per-point target (ceil, never negative)."""
    out = frame.copy()
    out["Required public points"] = out[STOCK].apply(lambda v: math.ceil(v / target))
    out["Additional points required"] = (out["Required public points"] - out[PROJECTED]).clip(lower=0)
    return out


def regional_results(df, scenario, target):
    """Regional rows only (World excluded) with dense priority rank, best first."""
    sel = additional_points(df[df["Scenario"] == scenario], target)
    reg = sel[~is_world(sel["Region"])].copy()
    reg["Priority rank"] = reg["Additional points required"].rank(method="dense", ascending=False).astype(int)
    return reg.sort_values(["Additional points required", "Region"], ascending=[False, True]).reset_index(drop=True)


def sensitivity_tables(df, scenario, targets=TARGET_OPTIONS):
    """Rank and additional points for every region under every target (selected scenario)."""
    ranks, adds = {}, {}
    for t in targets:
        r = regional_results(df, scenario, t).set_index("Region")
        ranks[f"Rank @ {t}"] = r["Priority rank"]
        adds[f"Additional @ {t}"] = r["Additional points required"]
    rank_df = pd.DataFrame(ranks)
    add_df = pd.DataFrame(adds)
    order = add_df.iloc[:, 1 if add_df.shape[1] > 1 else 0].sort_values(ascending=False).index  # order by middle target
    return rank_df.loc[order].reset_index(), add_df.loc[order].reset_index()


def top_regions_by_target(df, scenario, targets=TARGET_OPTIONS):
    """Which region(s) hold priority rank 1 for each target. Returns {target: [regions]}."""
    out = {}
    for t in targets:
        r = regional_results(df, scenario, t)
        out[t] = r.loc[r["Priority rank"] == 1, "Region"].tolist()
    return out


def priority_changes_with_target(top_by_target):
    """True if the set of rank-1 regions is not identical for every target."""
    sets = {tuple(sorted(v)) for v in top_by_target.values()}
    return len(sets) > 1


def pareto_table(df, scenario, target):
    """Share of the total estimated additional points per region, largest first, with cumulative %."""
    r = regional_results(df, scenario, target)[["Region", "Additional points required"]].copy()
    total = r["Additional points required"].sum()
    if total > 0:
        r["Share of total (%)"] = r["Additional points required"] / total * 100
    else:
        r["Share of total (%)"] = 0.0
    r["Cumulative share (%)"] = r["Share of total (%)"].cumsum()
    return r


def run_quality_checks(raw_df, df, scenario, target, data_file_name):
    """Self-checks shown in the app. Returns a DataFrame with Check / Result / Detail."""
    checks = []

    def add(name, ok, detail=""):
        checks.append({"Check": name, "Result": "PASS" if ok else "FAIL", "Detail": detail})

    add("Data file loaded", True, f"{data_file_name} ({len(raw_df)} rows)")

    missing = [c for c in REQUIRED_COLUMNS if c not in raw_df.columns]
    add("All required columns present", not missing, "none missing" if not missing else ", ".join(missing))

    present = [c for c in REQUIRED_COLUMNS if c in raw_df.columns]
    nan_rows = int(raw_df[present].isna().any(axis=1).sum())
    add("No empty or non-numeric cells in required columns", nan_rows == 0, f"{nan_rows} affected rows")

    scen = sorted(df["Scenario"].unique().tolist())
    both = all(
        set(df.loc[df["Region"] == reg, "Scenario"]) >= {"CPS", "STEPS"} for reg in df["Region"].unique()
    )
    add("Every region has both CPS and STEPS rows", both, f"scenarios found: {', '.join(scen)}")

    reg = regional_results(df, scenario, target)
    add("World aggregate excluded from regional table", not is_world(reg["Region"]).any(),
        f"{len(reg)} regions in table")

    # ceil check done two independent ways: required*target >= stock and (required-1)*target < stock
    all_rows = additional_points(df, target)
    req = all_rows["Required public points"]
    ceil_ok = bool(((req * target >= all_rows[STOCK]) & ((req - 1) * target < all_rows[STOCK])).all())
    add(f"Required points are rounded UP (ceil) at target {target}", ceil_ok, f"{len(all_rows)} rows tested")

    gap_ok = bool((all_rows["Additional points required"] >= 0).all()) and bool(
        ((all_rows["Required public points"] - all_rows[PROJECTED]).clip(lower=0)
         == all_rows["Additional points required"]).all())
    add("Additional points = max(required - projected, 0), never negative", gap_ok, "")

    exp_rank = reg["Additional points required"].rank(method="dense", ascending=False).astype(int)
    add("Priority ranks are dense (ties share a rank)", bool((exp_rank == reg["Priority rank"]).all()), "")

    base = (df["Points needed to maintain 2025 ratio"] - df[PROJECTED]).clip(lower=0)
    base_ok = bool(((base - df["Additional points vs projection"]).abs() < 1).all())
    add("2025-ratio baseline columns are internally consistent", base_ok, "needed - projected = additional")

    monotone = True
    for sc in scen:
        totals = [regional_results(df, sc, t)["Additional points required"].sum() for t in TARGET_OPTIONS]
        monotone = monotone and totals[0] >= totals[1] >= totals[2]
    add("Stricter target (fewer EVs per point) never needs fewer points", monotone,
        "total additional points: target 8 >= 11 >= 15")

    return pd.DataFrame(checks)
