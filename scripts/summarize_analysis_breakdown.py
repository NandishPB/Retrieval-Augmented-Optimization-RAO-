
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    PROJECT_ROOT
    / "results"
    / "router_analysis"
    / "query_analysis_breakdown.csv"
)

df = pd.read_csv(INPUT_FILE)

stages = {
    "ParsingMs": "SQL Parsing",
    "NormalizationMs": "Normalization + Fingerprint",
    "StructuralExtractionMs": "Structural Feature Extraction",
    "PlanRetrievalMs": "Plan Retrieval (EXPLAIN)",
    "PlanExtractionMs": "Plan Feature Extraction",
    "TotalPipelineMs": "Total Pipeline",
    "UnaccountedMs": "Unaccounted Time",
}

print("\n========== STAGE-WISE TIMING SUMMARY ==========\n")

summary = []

for column, name in stages.items():
    summary.append({
        "Stage": name,
        "MeanMs": df[column].mean(),
        "MedianMs": df[column].median(),
        "MinMs": df[column].min(),
        "MaxMs": df[column].max(),
    })

summary_df = pd.DataFrame(summary)

print(
    summary_df.to_string(
        index=False,
        float_format=lambda x: f"{x:.3f}"
    )
)

print("\n========== OVERALL MEASUREMENT CHECK ==========\n")

print(f"Total measurements: {len(df)}")
print(f"Unique queries: {df['QueryID'].nunique()}")
print(f"Runs per query:\n{df.groupby('QueryID').size().value_counts().to_string()}")

print("\n========== FIVE SLOWEST QUERIES BY MEDIAN PIPELINE TIME ==========\n")

query_summary = (
    df.groupby("QueryID")
    .median(numeric_only=True)
    .sort_values("TotalPipelineMs", ascending=False)
)

columns = [
    "ParsingMs",
    "NormalizationMs",
    "StructuralExtractionMs",
    "PlanRetrievalMs",
    "PlanExtractionMs",
    "TotalPipelineMs",
]

print(
    query_summary[columns].head(5).to_string(
        float_format=lambda x: f"{x:.3f}"
    )
)

print("\n========== STAGE CONTRIBUTION ==========\n")

stage_columns = [
    "ParsingMs",
    "NormalizationMs",
    "StructuralExtractionMs",
    "PlanRetrievalMs",
    "PlanExtractionMs",
]

stage_totals = df[stage_columns].sum()
total = stage_totals.sum()

for column, value in stage_totals.items():
    print(
        f"{column}: {value / total * 100:.2f}%"
    )
