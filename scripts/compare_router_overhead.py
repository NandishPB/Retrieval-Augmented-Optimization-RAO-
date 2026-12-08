
import pandas as pd
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

baseline_file = (
    BASE / "results" / "router_analysis"
    / "job_router_research_dataset.csv"
)

overhead_file = (
    BASE / "results" / "router_analysis"
    / "query_analysis_overhead.csv"
)

baseline = pd.read_csv(baseline_file)
overhead = pd.read_csv(overhead_file)

# Keep successful analysis measurements
overhead = overhead[overhead["Status"] == "SUCCESS"].copy()

overhead["AnalysisTimeMs"] = pd.to_numeric(
    overhead["AnalysisTimeMs"], errors="coerce"
)

# Calculate average analysis time for each query
analysis_summary = (
    overhead.groupby("QueryID")["AnalysisTimeMs"]
    .agg(["mean", "median", "std"])
    .reset_index()
)

analysis_summary.columns = [
    "QueryID",
    "MeanAnalysisTimeMs",
    "MedianAnalysisTimeMs",
    "StdAnalysisTimeMs"
]

# Combine with existing baseline dataset
data = baseline.merge(
    analysis_summary,
    on="QueryID",
    how="inner"
)

numeric_columns = [
    "MeanExecutionTimeMs",
    "MeanPlanningTimeMs",
    "MeanAnalysisTimeMs",
    "EstimatedTotalCost"
]

for column in numeric_columns:
    data[column] = pd.to_numeric(
        data[column], errors="coerce"
    )

data["AnalysisToExecutionRatioPct"] = (
    data["MeanAnalysisTimeMs"]
    / data["MeanExecutionTimeMs"]
) * 100

data["AnalysisToPlanningRatio"] = (
    data["MeanAnalysisTimeMs"]
    / data["MeanPlanningTimeMs"]
)

valid = data.dropna(subset=numeric_columns)

print("\nDATASET INFORMATION")
print("Combined queries:", len(data))
print("Queries with valid baseline:", len(valid))

print("\nOVERALL METRICS")
print(
    valid[
        [
            "MeanAnalysisTimeMs",
            "MeanPlanningTimeMs",
            "MeanExecutionTimeMs",
            "AnalysisToExecutionRatioPct",
            "AnalysisToPlanningRatio"
        ]
    ].describe().round(3).to_string()
)

print("\n10 QUERIES WITH LOWEST EXECUTION TIME")
print(
    valid.nsmallest(10, "MeanExecutionTimeMs")[
        [
            "QueryID",
            "MeanAnalysisTimeMs",
            "MeanPlanningTimeMs",
            "MeanExecutionTimeMs",
            "AnalysisToExecutionRatioPct"
        ]
    ].round(3).to_string(index=False)
)

print("\n10 QUERIES WITH HIGHEST ANALYSIS-TO-EXECUTION RATIO")
print(
    valid.nlargest(10, "AnalysisToExecutionRatioPct")[
        [
            "QueryID",
            "MeanAnalysisTimeMs",
            "MeanPlanningTimeMs",
            "MeanExecutionTimeMs",
            "AnalysisToExecutionRatioPct"
        ]
    ].round(3).to_string(index=False)
)
