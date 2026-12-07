
import pandas as pd
from pathlib import Path


# --------------------------------------------------
# 1. Resolve project paths
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

FEATURES_FILE = (
    PROJECT_ROOT
    / "results"
    / "router_analysis"
    / "job_query_features.csv"
)

BASELINE_FILE = (
    PROJECT_ROOT
    / "results"
    / "baseline_automated"
    / "final_extraction_2026-12-06"
    / "baseline_summary.csv"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "results"
    / "router_analysis"
    / "job_router_research_dataset.csv"
)


# --------------------------------------------------
# 2. Load datasets
# --------------------------------------------------

features = pd.read_csv(FEATURES_FILE)
baseline = pd.read_csv(BASELINE_FILE)

features["QueryID"] = (
    features["query_file"]
    .str.replace(".sql", "", regex=False)
    .astype(str)
)

baseline["QueryID"] = baseline["QueryID"].astype(str)


# --------------------------------------------------
# 3. Add manually measured JOB 1a baseline
# --------------------------------------------------

manual_1a = {
    "QueryID": "1a",
    "MeasuredRuns": 5,
    "MeanExecutionTimeMs": 126.7438,
    "MedianExecutionTimeMs": 126.461,
    "MinExecutionTimeMs": 115.970,
    "MaxExecutionTimeMs": 132.810,
    "MeanPlanningTimeMs": 2.1614,
    "EstimatedTotalCost": 33106.13,
    "PlanNodeCount": 14,
    "DistinctPlanStructures": 1,
    "PlanConsistent": True
}

# Add the manual record using the same columns as the
# automated baseline summary.
manual_1a_df = pd.DataFrame(
    [manual_1a],
    columns=baseline.columns
)

baseline = pd.concat(
    [baseline, manual_1a_df],
    ignore_index=True
)


# --------------------------------------------------
# 4. Merge workload features and baseline results
# --------------------------------------------------

combined = features.merge(
    baseline,
    on="QueryID",
    how="left",
    validate="one_to_one"
)


# --------------------------------------------------
# 5. Identify baseline availability and source
# --------------------------------------------------

combined["BaselineAvailable"] = (
    combined["MeasuredRuns"].notna()
)

combined["BaselineSource"] = "Unavailable"

combined.loc[
    combined["BaselineAvailable"]
    & (combined["QueryID"] == "1a"),
    "BaselineSource"
] = "Manual"

combined.loc[
    combined["BaselineAvailable"]
    & (combined["QueryID"] != "1a"),
    "BaselineSource"
] = "Automated"


# --------------------------------------------------
# 6. Save combined dataset
# --------------------------------------------------

combined.to_csv(OUTPUT_FILE, index=False)


# --------------------------------------------------
# 7. Display summary
# --------------------------------------------------

print("\n========== COMBINED DATASET SUMMARY ==========")

print(f"Total queries             : {len(combined)}")

print(
    f"Queries with baseline     : "
    f"{combined['BaselineAvailable'].sum()}"
)

print(
    f"Queries without baseline  : "
    f"{(~combined['BaselineAvailable']).sum()}"
)

print("\nBaseline source distribution:")
print(combined["BaselineSource"].value_counts())

print("\nQueries without baseline:")
print(
    combined.loc[
        ~combined["BaselineAvailable"],
        ["QueryID", "query_file"]
    ].to_string(index=False)
)

print(f"\nOutput: {OUTPUT_FILE}")
