import pandas as pd
from pathlib import Path


# --------------------------------------------------
# 1. Resolve project paths
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    PROJECT_ROOT
    / "results"
    / "router_analysis"
    / "job_router_research_dataset.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "results" / "router_analysis"

CORRELATION_FILE = (
    OUTPUT_DIR / "performance_complexity_correlations.csv"
)

SUMMARY_FILE = (
    OUTPUT_DIR / "performance_complexity_summary.csv"
)

DERIVED_DATA_FILE = (
    OUTPUT_DIR / "performance_complexity_dataset.csv"
)

# --------------------------------------------------
# 2. Load and prepare dataset
# --------------------------------------------------

data = pd.read_csv(INPUT_FILE)

# Retain only queries with actual baseline measurements.
data = data[data["BaselineAvailable"] == True].copy()

# Convert relevant columns to numeric.
features = [
    "table_count",
    "join_count",
    "predicate_count",
    "filter_predicate_count",
    "join_condition_count",
    "aggregation_count",
    "total_cost",
    "total_node_count",
    "scan_node_count",
    "join_node_count",
    "maximum_plan_depth",
    "MeanPlanningTimeMs"
]

targets = [
    "MeanExecutionTimeMs",
    "MeanPlanningTimeMs"
]

for column in features + ["MeanExecutionTimeMs"]:
    data[column] = pd.to_numeric(
        data[column],
        errors="coerce"
    )

data = data.dropna(
    subset=["MeanExecutionTimeMs", "MeanPlanningTimeMs"]
)

print("========== DATASET INFORMATION ==========")
print(f"Queries analyzed: {len(data)}")
print(f"Queries excluded: {113 - len(data)}")


# --------------------------------------------------
# 3. Calculate execution and planning statistics
# --------------------------------------------------

data["PlanningToExecutionRatioPct"] = (
    data["MeanPlanningTimeMs"]
    / data["MeanExecutionTimeMs"]
) * 100

data.to_csv(DERIVED_DATA_FILE, index=False)

summary_columns = [
    "MeanExecutionTimeMs",
    "MeanPlanningTimeMs",
    "PlanningToExecutionRatioPct",
    "table_count",
    "join_count",
    "predicate_count",
    "total_cost",
    "total_node_count",
    "maximum_plan_depth"
]

summary = data[summary_columns].describe().T

summary = summary.reset_index()
summary = summary.rename(columns={"index": "Metric"})

summary.to_csv(SUMMARY_FILE, index=False)


# --------------------------------------------------
# 4. Calculate Pearson and Spearman correlations
# --------------------------------------------------

complexity_features = [
    "table_count",
    "join_count",
    "predicate_count",
    "filter_predicate_count",
    "join_condition_count",
    "aggregation_count",
    "total_cost",
    "total_node_count",
    "scan_node_count",
    "join_node_count",
    "maximum_plan_depth"
]

targets = [
    "MeanExecutionTimeMs",
    "MeanPlanningTimeMs",
    "PlanningToExecutionRatioPct"
]

correlation_records = []

for feature in complexity_features:

    for target in targets:

        valid = data[[feature, target]].dropna()

        if len(valid) < 2:
            continue

        pearson = valid[feature].corr(
            valid[target],
            method="pearson"
        )

        spearman = valid[feature].corr(
            valid[target],
            method="spearman"
        )

        correlation_records.append({
            "Feature": feature,
            "PerformanceMetric": target,
            "PearsonCorrelation": pearson,
            "SpearmanCorrelation": spearman,
            "SampleCount": len(valid)
        })


correlations = pd.DataFrame(correlation_records)

correlations = correlations.sort_values(
    by=["PerformanceMetric", "SpearmanCorrelation"],
    ascending=[True, False]
)

correlations.to_csv(
    CORRELATION_FILE,
    index=False
)


# --------------------------------------------------
# 5. Display results
# --------------------------------------------------

print("\n========== EXECUTION AND PLANNING STATISTICS ==========")

print(
    data[
        [
            "MeanExecutionTimeMs",
            "MeanPlanningTimeMs",
            "PlanningToExecutionRatioPct"
        ]
    ].describe().round(3)
)

print("\n========== CORRELATION RESULTS ==========")

for target in targets:

    print(f"\nPerformance metric: {target}")

    result = correlations[
        correlations["PerformanceMetric"] == target
    ]

    print(
        result[
            [
                "Feature",
                "PearsonCorrelation",
                "SpearmanCorrelation"
            ]
        ].round(4).to_string(index=False)
    )


print("\n========== OUTPUT FILES ==========")
print(f"Summary      : {SUMMARY_FILE}")
print(f"Correlations : {CORRELATION_FILE}")
print(f"Derived data: {DERIVED_DATA_FILE}")

print("\nPerformance-complexity analysis completed.")
