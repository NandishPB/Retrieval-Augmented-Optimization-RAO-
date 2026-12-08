
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    PROJECT_ROOT
    / "results"
    / "router_analysis"
    / "connection_strategy_comparison.csv"
)

df = pd.read_csv(INPUT_FILE)

print("\n========== MEASUREMENT VALIDATION ==========\n")

print(f"Total measurements: {len(df)}")

print("\nMeasurements by strategy:")
print(df["Strategy"].value_counts().to_string())

print("\nUnique queries:", df["QueryID"].nunique())

print("\n========== OVERALL STRATEGY COMPARISON ==========\n")

summary = (
    df.groupby("Strategy")
    .agg(
        MeanConnectionMs=("ConnectionMs", "mean"),
        MedianConnectionMs=("ConnectionMs", "median"),
        MeanExplainRoundTripMs=("ExplainRoundTripMs", "mean"),
        MedianExplainRoundTripMs=("ExplainRoundTripMs", "median"),
        MeanTotalMs=("TotalMs", "mean"),
        MedianTotalMs=("TotalMs", "median"),
        MinTotalMs=("TotalMs", "min"),
        MaxTotalMs=("TotalMs", "max"),
    )
)

print(
    summary.to_string(
        float_format=lambda x: f"{x:.3f}"
    )
)

print("\n========== PER-QUERY COMPARISON ==========\n")

per_query = (
    df.groupby(["QueryID", "Strategy"])["TotalMs"]
    .median()
    .unstack()
)

per_query["SavedMs"] = (
    per_query["NewConnection"]
    - per_query["ReusedConnection"]
)

per_query["ImprovementPct"] = (
    per_query["SavedMs"]
    / per_query["NewConnection"]
    * 100
)

print(
    per_query[
        ["NewConnection", "ReusedConnection", "SavedMs", "ImprovementPct"]
    ]
    .describe()
    .to_string(float_format=lambda x: f"{x:.3f}")
)

print("\n========== FIVE QUERIES WITH LARGEST SAVINGS ==========\n")

print(
    per_query.sort_values("SavedMs", ascending=False)
    .head(5)
    .to_string(float_format=lambda x: f"{x:.3f}")
)

print("\n========== FIVE QUERIES WITH SMALLEST SAVINGS ==========\n")

print(
    per_query.sort_values("SavedMs")
    .head(5)
    .to_string(float_format=lambda x: f"{x:.3f}")
)

print("\n========== CONNECTION COST ==========\n")

new_connection_cost = df.loc[
    df["Strategy"] == "NewConnection",
    "ConnectionMs"
]

print(f"Mean connection establishment: {new_connection_cost.mean():.3f} ms")
print(f"Median connection establishment: {new_connection_cost.median():.3f} ms")
