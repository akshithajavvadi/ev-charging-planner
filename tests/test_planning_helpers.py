"""Run from the repository root:  python tests/test_planning_helpers.py"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
import planning_helpers as h

PLAN = str(ROOT / "data" / "EV_charging_planning_results.csv")
TARGET_CSV = str(ROOT / "data" / "EV_charging_target_comparison_CORRECTED.csv")
PRIORITY_CSV = str(ROOT / "data" / "EV_charging_regional_priorities_CORRECTED.csv")
T = "Target (EVs per public point)"


def load():
    df = pd.read_csv(PLAN)
    df["Region"] = df["Region"].astype(str).str.strip()
    df["Scenario"] = df["Scenario"].astype(str).str.strip().str.upper()
    return df


def test_matches_corrected_target_csv():
    df, ref = load(), pd.read_csv(TARGET_CSV)
    for t in h.TARGET_OPTIONS:
        calc = h.additional_points(df, t)
        m = calc.merge(ref[ref[T] == t], on=["Region", "Scenario"])
        assert len(m) == 18
        assert (m["Required public points"] == m["Points required"]).all()
        assert (m["Additional points required_x"] == m["Additional points required_y"]).all()


def test_ranks_match_corrected_priority_csv():
    df, ref = load(), pd.read_csv(PRIORITY_CSV)
    for sc in ["CPS", "STEPS"]:
        for t in h.TARGET_OPTIONS:
            r = h.regional_results(df, sc, t)
            m = r.merge(ref[(ref.Scenario == sc) & (ref[T] == t)], on="Region")
            assert len(m) == 8
            assert (m["Priority rank_x"] == m["Priority rank_y"]).all()


def test_top_region_changes_with_target_cps():
    top = h.top_regions_by_target(load(), "CPS")
    assert top[8] == ["China"] and top[11] == ["Europe"] and top[15] == ["Europe"]
    assert h.priority_changes_with_target(top)


def test_pareto_cps_target_11():
    p = h.pareto_table(load(), "CPS", 11)
    assert abs(p["Cumulative share (%)"].iloc[-1] - 100) < 1e-9
    assert 82 < p["Cumulative share (%)"].iloc[1] < 84      # top two regions ~83%


def test_quality_checks_pass_on_real_data():
    raw, df = pd.read_csv(PLAN), load()
    for sc in ["CPS", "STEPS"]:
        for t in h.TARGET_OPTIONS:
            res = h.run_quality_checks(raw, df, sc, t, PLAN)
            assert (res["Result"] == "PASS").all(), res[res["Result"] == "FAIL"]


def test_quality_checks_catch_a_rounding_error():
    """If someone changes ceil() into round(), the app's own check must notice."""
    import math
    original = math.ceil
    try:
        h.math.ceil = lambda v: round(v)
        res = h.run_quality_checks(pd.read_csv(PLAN), load(), "CPS", 11, PLAN)
        assert (res["Result"] == "FAIL").any()
    finally:
        h.math.ceil = original


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"\n{len(tests)} tests passed")
