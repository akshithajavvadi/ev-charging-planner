from pathlib import Path
import math

import pandas as pd
import streamlit as st

from tqm_helpers import (
    TARGET_OPTIONS,
    pareto_table,
    priority_changes_with_target,
    run_quality_checks,
    sensitivity_tables,
    top_regions_by_target,
)

# ------------------------------------------------------------
# Page setup and visual styling
# ------------------------------------------------------------
st.set_page_config(
    page_title="EV Charging Infrastructure Planner",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.7rem; padding-bottom: 2.5rem; max-width: 1450px;}
    .hero {
        padding: 1.35rem 1.5rem;
        border-radius: 16px;
        border: 1px solid rgba(128,128,128,.25);
        background: linear-gradient(120deg, rgba(20,130,120,.16), rgba(65,105,225,.08));
        margin-bottom: 1.1rem;
    }
    .hero-kicker {font-size: .78rem; letter-spacing: .12em; text-transform: uppercase; font-weight: 700; opacity: .8;}
    .hero h1 {font-size: clamp(1.8rem, 3vw, 2.65rem); margin: .35rem 0 .55rem 0; line-height: 1.15;}
    .hero p {font-size: 1rem; margin: 0; max-width: 900px; opacity: .92;}
    div[data-testid="stMetric"] {border: 1px solid rgba(128,128,128,.22); padding: 1rem 1rem .85rem 1rem; border-radius: 13px; background: rgba(128,128,128,.045);}
    div[data-testid="stMetricLabel"] {font-size: .9rem;}
    .section-note {opacity: .8; font-size: .93rem; margin-top: -.35rem; margin-bottom: .8rem;}
    .small-note {font-size: .83rem; opacity: .78;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero">
      <div class="hero-kicker">Total Quality Management · Decision-support tool</div>
      <h1>EV Adoption & Public Charging Infrastructure Planner</h1>
      <p>Explore projected electric-vehicle adoption, compare charging-planning assumptions, and identify regions with the largest estimated public charging-point requirements.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ------------------------------------------------------------
# Load and validate project data
# ------------------------------------------------------------
# Find the corrected planning CSV first, then fall back to the original filename.
APP_DIR = Path(__file__).resolve().parent
DATA_CANDIDATES = [
    APP_DIR / "TQM NEW" / "EV_charging_planning_results_CORRECTED.csv",
    APP_DIR / "TQM NEW" / "EV_charging_planning_results(4).csv",
    APP_DIR / "TQM NEW" / "EV_charging_planning_results.csv",
    APP_DIR / "EV_charging_planning_results_CORRECTED.csv",
    APP_DIR / "EV_charging_planning_results(4).csv",
    APP_DIR / "EV_charging_planning_results.csv",
]
DATA_FILE = next((candidate for candidate in DATA_CANDIDATES if candidate.exists()), DATA_CANDIDATES[0])

if not DATA_FILE.exists():
    st.error(
        "Dataset not found. Expected `TQM NEW/EV_charging_planning_results.csv` "
        "inside the project folder. Keep this app file in the main TQMproject folder."
    )
    st.stop()

try:
    df = pd.read_csv(DATA_FILE)
    raw_df = df.copy()  # untouched copy, used by the Quality checks tab
except Exception as error:
    st.error(f"Could not read the planning dataset: {error}")
    st.stop()

required_columns = [
    "Region",
    "Scenario",
    "2025 EV LDVs per point",
    "2035 EV LDV stock (projected)",
    "2035 public points (projected)",
    "Points needed to maintain 2025 ratio",
    "Additional points vs projection",
    "Additional points vs projection (%)",
]
missing_columns = [column for column in required_columns if column not in df.columns]
if missing_columns:
    st.error("The dataset is missing required columns: " + ", ".join(missing_columns))
    st.stop()

# Normalise fields used in calculations without modifying the source file.
df = df.copy()
df["Region"] = df["Region"].astype(str).str.strip()
df["Scenario"] = df["Scenario"].astype(str).str.strip().str.upper()
for column in required_columns[2:]:
    df[column] = pd.to_numeric(df[column], errors="coerce")

if df[required_columns].isna().any().any():
    st.warning("Some required data cells are empty or non-numeric. Check the source CSV before relying on affected results.")
    df = df.dropna(subset=required_columns).copy()

if df.empty:
    st.error("No valid rows remain after checking the required columns.")
    st.stop()

scenario_options = sorted(df["Scenario"].dropna().unique().tolist())
if not scenario_options:
    st.error("No scenario values were found in the dataset.")
    st.stop()

# ------------------------------------------------------------
# Sidebar controls
# ------------------------------------------------------------
st.sidebar.title("Planning controls")
st.sidebar.caption("Change the assumptions to explore how estimated requirements respond.")

# ------------------------------------------------------------
# Guide and interpretation in the sidebar
# ------------------------------------------------------------
with st.sidebar.expander("Guide & interpretation", expanded=False):

    st.markdown("### 1. Understanding the scenarios")

    st.markdown(
        """
        **CPS — Current Policies Scenario**

        Explores an outlook based on current policies.

        **STEPS — Stated Policies Scenario**

        Explores an outlook based on stated policies and measures.

        Both are scenario-based pathways from the source data, not
        guaranteed predictions of the future.
        """
    )

    st.divider()

    st.markdown("### 2. Understanding the planning target")

    st.markdown(
        """
        Choose a target of **8, 11 or 15 EVs per public charging point**.

        A lower target means planning for more public charging points
        per EV. A higher target means fewer points per EV.

        These targets are illustrative assumptions used to compare
        planning outcomes, not official universal standards.
        """
    )

    st.divider()

    st.markdown("### 3. What do the results mean?")

    st.markdown(
        """
        **Required public points:** Estimated points needed to meet
        the selected EV-per-point target.

        **Additional points indicated:** The amount by which the
        calculated requirement exceeds the projected points, if any.

        A result of zero means the target-based calculation does not
        indicate additional points are needed. It does not mean
        charging infrastructure is unnecessary or sufficient everywhere.

        **Regional priority ranking:** Ranks regions by their estimated
        additional-point requirement under the selected assumptions.
        """
    )

    st.divider()

    st.markdown("### 4. Why are there two planning approaches?")

    st.markdown(
        """
        **2025-ratio baseline:** Estimates the points needed to maintain
        the reported 2025 EV-to-public-point ratio.

        **Target-based approach:** Calculates the points needed using
        the selected target of 8, 11 or 15 EVs per point.

        The results can differ because the methods use different
        assumptions. Compare them as alternative planning approaches,
        not as interchangeable calculations.
        """
    )

    st.divider()

    
    st.markdown(
    """
    These estimates depend on the source dataset and selected planning
    assumptions. The model does not independently account for:

    - Charger power and charging speed
    - Charger utilisation, queues or demand patterns
    - Geographic coverage or exact installation locations
    - Private charging availability
    - Electricity-grid capacity and constraints

    The results support preliminary comparison and planning discussions.
    They do not confirm actual charging shortages, determine optimal
    locations or constitute a construction-ready infrastructure plan.
    """
)


st.sidebar.caption(f"Data file loaded: {DATA_FILE.name}")

scenario = st.sidebar.selectbox(
    "EV adoption scenario",
    scenario_options,
    index=scenario_options.index("CPS") if "CPS" in scenario_options else 0,
)
target = st.sidebar.selectbox(
    "Planning target (EVs per public point)",
    [8, 11, 15],
    index=1,
    help="Illustrative planning assumptions, not official universal standards.",
)
st.sidebar.divider()
st.sidebar.markdown("**How to read the target**")
st.sidebar.caption(f"A target of {target} means planning for approximately one public charging point per {target} projected EVs.")
st.sidebar.markdown("**Important**")
st.sidebar.caption("These are scenario-based estimates, not confirmed shortages or installation instructions.")

# ------------------------------------------------------------
# Calculate the selected scenario and target
# ------------------------------------------------------------
selected = df[df["Scenario"] == scenario].copy()
selected["Required public points"] = selected["2035 EV LDV stock (projected)"].apply(
    lambda value: math.ceil(value / target) if pd.notna(value) else 0
)
selected["Additional points required"] = (
    selected["Required public points"] - selected["2035 public points (projected)"]
).clip(lower=0)
selected["Gap (% of projected points)"] = (
    selected["Additional points required"]
    / selected["2035 public points (projected)"].replace(0, pd.NA)
    * 100
).fillna(0)

is_world = selected["Region"].str.casefold().eq("world")
world = selected[is_world].copy()
regions = selected[~is_world].copy()
regions["Priority rank"] = regions["Additional points required"].rank(method="dense", ascending=False).astype(int)
regions = regions.sort_values(["Additional points required", "Region"], ascending=[False, True]).reset_index(drop=True)
regions = regions[["Priority rank"] + [c for c in regions.columns if c != "Priority rank"]]

# ------------------------------------------------------------
# Overview
# ------------------------------------------------------------
st.header("Planning overview")
st.markdown(
    f"<div class='section-note'>Selected scenario: <b>{scenario}</b> · Planning target: <b>{target} EVs per public charging point</b>. World aggregate is excluded from regional totals.</div>",
    unsafe_allow_html=True,
)

metric_columns = st.columns(4)
metric_columns[0].metric("Regions analysed", f"{len(regions):,}")
metric_columns[1].metric("Projected public points", f"{regions['2035 public points (projected)'].sum():,.0f}")
metric_columns[2].metric("Points indicated by target", f"{regions['Required public points'].sum():,.0f}")
metric_columns[3].metric("Additional points indicated", f"{regions['Additional points required'].sum():,.0f}")

st.caption(
    "‘Additional points indicated’ is the sum of regional estimates "
    "where the target-based requirement exceeds projected public "
    "charging points. A value of zero means no additional points are "
    "indicated by this calculation; it does not mean charging "
    "infrastructure is unnecessary or sufficient everywhere."
)

# ------------------------------------------------------------
# Key findings
# ------------------------------------------------------------
st.subheader("Key findings")

st.markdown(
    f"""
    - **Planning assumptions matter:** the estimated charging-point
      requirement changes with the selected scenario and target of
      {target} EVs per public charging point.

    - **Regional priorities differ:** the ranking highlights regions
      with the largest estimated additional-point requirements under
      the selected assumptions.

    - **Interpret results carefully:** these estimates support planning
      comparisons. They do not confirm actual shortages or identify
      specific installation locations.
    """
)


# ------------------------------------------------------------
# Main navigation sections
# ------------------------------------------------------------
overview_tab, comparison_tab, baseline_tab, sensitivity_tab, quality_tab, methodology_tab = st.tabs(
    [
        "Regional priorities",
        "CPS vs STEPS",
        "Planning approaches",
        "Sensitivity & Pareto",
        "Quality checks",
        "Method & limitations",
    ]
)

with overview_tab:
    st.subheader("Where are the largest estimated requirements?")
    st.markdown("<div class='section-note'>Regions are ranked by estimated additional public charging points under the selected scenario and target.</div>", unsafe_allow_html=True)
    chart_data = regions.set_index("Region")["Additional points required"].sort_values(ascending=True)
    st.bar_chart(chart_data, horizontal=True, height=380)

    st.subheader("Regional priority ranking")
    display_columns = [
        "Priority rank", "Region", "Scenario", "2035 EV LDV stock (projected)",
        "2035 public points (projected)", "Required public points",
        "Additional points required", "Gap (% of projected points)",
    ]
    st.dataframe(
        regions[display_columns].style.format({
            "2035 EV LDV stock (projected)": "{:,.0f}",
            "2035 public points (projected)": "{:,.0f}",
            "Required public points": "{:,.0f}",
            "Additional points required": "{:,.0f}",
            "Gap (% of projected points)": "{:.2f}%",
        }),
        use_container_width=True,
        hide_index=True,
    )
    regional_csv = regions[display_columns].to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download regional planning results (CSV)",
        data=regional_csv,
        file_name=f"ev_charging_plan_{scenario}_{target}_evs_per_point.csv",
        mime="text/csv",
        key="regional_download",
    )

    if not world.empty:
        with st.expander("View the World aggregate separately"):
            global_row = world.iloc[0]
            g1, g2, g3 = st.columns(3)
            g1.metric("Projected global public points", f"{global_row['2035 public points (projected)']:,.0f}")
            g2.metric("Points indicated by target", f"{global_row['Required public points']:,.0f}")
            g3.metric("Additional points indicated", f"{global_row['Additional points required']:,.0f}")
            st.caption("The World aggregate is reported separately to avoid adding it to regional totals.")

with comparison_tab:
    st.subheader("Compare CPS and STEPS under the same planning targets")
    st.markdown("<div class='section-note'>This comparison uses the full dataset and is independent of the scenario selected in the sidebar.</div>", unsafe_allow_html=True)

    comparison_rows = []
    regional_df = df[~df["Region"].str.casefold().eq("world")].copy()
    for target_option in [8, 11, 15]:
        for _, row in regional_df.iterrows():
            required_points = math.ceil(row["2035 EV LDV stock (projected)"] / target_option)
            additional_points = max(required_points - row["2035 public points (projected)"], 0)
            comparison_rows.append({
                "Region": row["Region"],
                "Scenario": row["Scenario"],
                "Planning target (EVs per point)": target_option,
                "Additional points required": additional_points,
            })

    comparison_long = pd.DataFrame(comparison_rows)
    comparison_wide = comparison_long.pivot_table(
        index="Region",
        columns=["Planning target (EVs per point)", "Scenario"],
        values="Additional points required",
        aggfunc="first",
    )
    expected_columns = [(t, s) for t in [8, 11, 15] for s in ["CPS", "STEPS"]]
    comparison_wide = comparison_wide.reindex(columns=expected_columns)
    comparison_wide.columns = [f"Target {t} — {s}" for t, s in comparison_wide.columns]
    comparison_wide = comparison_wide.reset_index()

    st.dataframe(
        comparison_wide.style.format({c: "{:,.0f}" for c in comparison_wide.columns if c != "Region"}),
        use_container_width=True,
        hide_index=True,
    )

    # Chart comparison at the currently selected target
    target_compare = comparison_long[comparison_long["Planning target (EVs per point)"] == target]
    target_chart = target_compare.pivot(index="Region", columns="Scenario", values="Additional points required")
    st.subheader(f"Visual comparison at the selected target ({target} EVs per point)")
    st.bar_chart(target_chart, horizontal=True, height=380)
    st.caption("For the same region and target, differences between CPS and STEPS reflect differences in the scenario projections and projected public charging-point values in the source data.")

    comparison_csv = comparison_wide.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download CPS vs STEPS comparison (CSV)",
        data=comparison_csv,
        file_name="ev_cps_vs_steps_target_comparison.csv",
        mime="text/csv",
        key="cps_steps_comparison_download",
    )

with baseline_tab:
    st.subheader("Two ways to estimate charging-point needs")
    st.markdown("<div class='section-note'>The project contains a 2025-ratio baseline and an alternative set of illustrative EV-per-point targets. They answer related but different planning questions.</div>", unsafe_allow_html=True)

    left, right = st.columns(2)
    with left:
        st.markdown("#### Approach 1 · Maintain the 2025 ratio")
        st.write("Estimates the number of public charging points needed in 2035 if each region maintains its reported 2025 EV-to-public-point ratio.")
        st.caption("Uses the existing baseline fields in the project CSV.")
    with right:
        st.markdown("#### Approach 2 · Apply a planning target")
        st.write("Estimates required public points by dividing projected 2035 EV stock by a selected target of 8, 11 or 15 EVs per public point.")
        st.caption("Targets are illustrative assumptions, not official universal standards.")

    st.subheader("Baseline comparison for the selected scenario")
    baseline = df[(df["Scenario"] == scenario) & (~df["Region"].str.casefold().eq("world"))].copy()
    baseline = baseline.sort_values("Additional points vs projection", ascending=False)
    baseline_display = baseline[[
        "Region", "2025 EV LDVs per point", "Points needed to maintain 2025 ratio",
        "2035 public points (projected)", "Additional points vs projection",
        "Additional points vs projection (%)",
    ]].rename(columns={
        "2025 EV LDVs per point": "2025 EVs per public point",
        "Points needed to maintain 2025 ratio": "2035 points at 2025 ratio",
        "2035 public points (projected)": "2035 projected public points",
        "Additional points vs projection": "Additional points (baseline)",
        "Additional points vs projection (%)": "Baseline gap (% of projection)",
    })
    st.dataframe(
        baseline_display.style.format({
            "2025 EVs per public point": "{:.2f}",
            "2035 points at 2025 ratio": "{:,.0f}",
            "2035 projected public points": "{:,.0f}",
            "Additional points (baseline)": "{:,.0f}",
            "Baseline gap (% of projection)": "{:.2f}%",
        }),
        use_container_width=True,
        hide_index=True,
    )
    baseline_csv = baseline_display.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download 2025-ratio baseline results (CSV)",
        data=baseline_csv,
        file_name=f"ev_2025_ratio_baseline_{scenario}.csv",
        mime="text/csv",
        key="baseline_download",
    )
    st.info("The two approaches should be interpreted as alternative planning approaches. Their assumptions differ, so their results need not match.")

# ------------------------------------------------------------
# India-specific interpretation
# ------------------------------------------------------------
with st.expander("India-specific insights", expanded=False):
    st.subheader("India: 2035 EV adoption and charging infrastructure")

    india = df[
        (df["Region"].str.casefold() == "india")
        & (df["Scenario"].isin(["CPS", "STEPS"]))
    ].copy()

    if india.empty:
        st.warning("India data was not found in the planning dataset.")
    else:
        india = india.drop_duplicates(subset=["Scenario"]).set_index("Scenario")

        if all(s in india.index for s in ["CPS", "STEPS"]):
            cps = india.loc["CPS"]
            steps = india.loc["STEPS"]

            c1, c2 = st.columns(2)

            with c1:
                st.markdown("#### CPS")
                st.metric(
                    "Projected 2035 EV stock",
                    f"{cps['2035 EV LDV stock (projected)']:,.0f}"
                )
                st.metric(
                    "Projected public charging points",
                    f"{cps['2035 public points (projected)']:,.0f}"
                )
                st.metric(
                    "Additional points indicated by 2025 ratio",
                    f"{cps['Additional points vs projection']:,.0f}"
                )

            with c2:
                st.markdown("#### STEPS")
                st.metric(
                    "Projected 2035 EV stock",
                    f"{steps['2035 EV LDV stock (projected)']:,.0f}"
                )
                st.metric(
                    "Projected public charging points",
                    f"{steps['2035 public points (projected)']:,.0f}"
                )
                st.metric(
                    "Additional points indicated by 2025 ratio",
                    f"{steps['Additional points vs projection']:,.0f}"
                )

            india_chart = pd.DataFrame({
                "Scenario": ["CPS", "STEPS"],
                "EV stock": [
                    cps["2035 EV LDV stock (projected)"],
                    steps["2035 EV LDV stock (projected)"],
                ],
                "Public charging points": [
                    cps["2035 public points (projected)"],
                    steps["2035 public points (projected)"],
                ],
            }).set_index("Scenario")

            st.markdown("#### Scenario comparison")
            st.bar_chart(india_chart)

            st.markdown("#### What do these results suggest?")
            st.write(
                "Under the dataset's STEPS projection, India has a higher "
                "projected 2035 EV stock and more projected public charging "
                "points than under CPS. The 2025-ratio baseline also indicates "
                "a larger additional-point requirement under STEPS."
            )

            st.caption(
                "These are scenario-based estimates using the existing project "
                "dataset. The 2025-ratio baseline and the selectable EV-per-point "
                "targets are different planning approaches. The estimates do "
                "not confirm actual shortages or determine charger locations."
            )
        else:
            st.warning("Both CPS and STEPS rows are required for comparison.")


with sensitivity_tab:
    st.subheader("Does the priority order depend on the planning target?")
    st.markdown(
        "<div class='section-note'>Sensitivity analysis: the same regions are ranked under each illustrative target "
        "(8, 11 and 15 EVs per public point) for the selected scenario. Rank 1 = largest estimated additional requirement.</div>",
        unsafe_allow_html=True,
    )
    rank_table, add_table = sensitivity_tables(df, scenario)
    top_by_target = top_regions_by_target(df, scenario)
    top_cols = st.columns(len(TARGET_OPTIONS))
    for col, t in zip(top_cols, TARGET_OPTIONS):
        col.metric(f"Top-ranked region @ {t}", " / ".join(top_by_target[t]))
    if priority_changes_with_target(top_by_target):
        st.warning("The top-ranked region changes with the planning target, so the target assumption should be stated "
                   "whenever a priority region is reported.")
    else:
        st.success("The top-ranked region is the same under all three targets for this scenario.")
    st.markdown("**Priority rank by target**")
    st.dataframe(rank_table, use_container_width=True, hide_index=True)
    st.markdown("**Additional public points indicated by target**")
    st.dataframe(
        add_table.style.format({c: "{:,.0f}" for c in add_table.columns if c != "Region"}),
        use_container_width=True,
        hide_index=True,
    )

    st.subheader(f"Pareto view at the selected target ({target} EVs per point)")
    st.caption("Which few regions account for most of the estimated additional requirement?")
    pareto = pareto_table(df, scenario, target)
    if pareto["Additional points required"].sum() > 0:
        top2 = pareto["Cumulative share (%)"].iloc[1] if len(pareto) > 1 else pareto["Cumulative share (%)"].iloc[0]
        st.info(f"The top two regions account for about {top2:.0f}% of the estimated additional points "
                f"under {scenario} at {target} EVs per point.")
    st.bar_chart(pareto.set_index("Region")["Additional points required"], horizontal=True, height=320)
    st.dataframe(
        pareto.style.format({
            "Additional points required": "{:,.0f}",
            "Share of total (%)": "{:.1f}",
            "Cumulative share (%)": "{:.1f}",
        }),
        use_container_width=True,
        hide_index=True,
    )
    st.caption("Concentration shown here is an estimate under illustrative targets, not a confirmed shortage.")

with quality_tab:
    st.subheader("Automated quality checks on the data and calculations")
    st.markdown(
        "<div class='section-note'>These checks re-test the loaded data and the formulas every time the app runs "
        "(the Check step of PDCA). They test calculation logic and internal consistency. They cannot confirm that the "
        "charging-point counts in the source data are true in the real world.</div>",
        unsafe_allow_html=True,
    )
    quality = run_quality_checks(raw_df, df, scenario, target, DATA_FILE.name)
    failed = int((quality["Result"] == "FAIL").sum())
    if failed == 0:
        st.success(f"All {len(quality)} checks passed for scenario {scenario} at {target} EVs per point.")
    else:
        st.error(f"{failed} of {len(quality)} checks failed. Do not rely on the results until this is resolved.")
    st.dataframe(quality, use_container_width=True, hide_index=True)

with methodology_tab:
    st.subheader("How the estimates are calculated")
    st.markdown("**Target-based approach**")
    st.latex(r"\text{Required public points} = \left\lceil \frac{\text{Projected 2035 EV stock}}{\text{EVs per point target}} \right\rceil")
    st.latex(r"\text{Additional points indicated} = \max(\text{Required points} - \text{Projected public points},\ 0)")
    st.markdown("**2025-ratio baseline**")
    st.write("Uses the pre-calculated baseline columns supplied in the project dataset to estimate 2035 public points needed to maintain the reported 2025 EV-to-point ratio.")

    st.subheader("Interpretation")
    st.write("The regional ranking identifies where the calculated additional-point estimate is largest under the selected assumptions. It can support comparison and discussion of planning priorities, but it does not prove an actual charging shortage.")
    st.subheader("Limitations")
    st.markdown(
        "- The 8, 11 and 15 EV-per-point targets are illustrative assumptions, not official universal standards.\n"
        "- The estimates do not independently model charger power, utilisation, queues, geographic coverage, private charging, grid constraints or local travel patterns.\n"
        "- Results depend on the projections and assumptions in the source dataset.\n"
        "- The World aggregate is shown separately and excluded from regional totals.\n"
        "- The tool supports preliminary comparison; it is not a site-selection model or construction-ready plan."
    )

st.divider()
st.markdown(
    "<div class='small-note'>Built for the TQM project: Electric Vehicle Adoption and Public Charging Infrastructure Planning. Results are scenario-based estimates intended to support transparent comparison of planning assumptions.</div>",
    unsafe_allow_html=True,
)
