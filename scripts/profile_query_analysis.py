
import csv
import time
from pathlib import Path

from src.analysis.sql_parser import (
    parse_sql,
    get_query_type,
    get_tables,
)
from src.analysis.query_normalizer import (
    normalize_query,
    generate_query_fingerprint,
)
from src.analysis.feature_extractor import extract_features
from src.analysis.plan_analyzer import (
    get_query_plan,
    extract_plan_features,
)


# --------------------------------------------------
# 1. Project paths and configuration
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

QUERY_DIR = PROJECT_ROOT / "datasets" / "job" / "queries" / "job"

OUTPUT_DIR = PROJECT_ROOT / "results" / "router_analysis"

OUTPUT_FILE = OUTPUT_DIR / "query_analysis_breakdown.csv"

REPETITIONS = 3


# --------------------------------------------------
# 2. Profile one query-analysis pipeline
# --------------------------------------------------

def profile_query(query: str) -> dict:

    total_start = time.perf_counter()

    # Stage 1: SQL parsing and basic query information
    start = time.perf_counter()

    expression = parse_sql(query)
    query_type = get_query_type(expression)
    tables = get_tables(expression)

    parsing_ms = (time.perf_counter() - start) * 1000

    # Stage 2: Normalization and fingerprint generation
    start = time.perf_counter()

    normalized_query = normalize_query(query)
    fingerprint = generate_query_fingerprint(query)

    normalization_ms = (time.perf_counter() - start) * 1000

    # Stage 3: Structural feature extraction
    start = time.perf_counter()

    structural_features = extract_features(query)

    structural_extraction_ms = (
        time.perf_counter() - start
    ) * 1000

    # Stage 4: PostgreSQL plan retrieval
    start = time.perf_counter()

    plan = get_query_plan(query)

    plan_retrieval_ms = (
        time.perf_counter() - start
    ) * 1000

    # Stage 5: Plan feature extraction
    start = time.perf_counter()

    plan_features = extract_plan_features(plan)

    plan_extraction_ms = (
        time.perf_counter() - start
    ) * 1000

    total_pipeline_ms = (
        time.perf_counter() - total_start
    ) * 1000

    stage_total_ms = (
        parsing_ms
        + normalization_ms
        + structural_extraction_ms
        + plan_retrieval_ms
        + plan_extraction_ms
    )

    return {
        "QueryType": query_type,
        "TableCount": len(tables),
        "Fingerprint": fingerprint,
        "NormalizedQuery": normalized_query,
        "StructuralFeatureCount": len(structural_features),
        "PlanFeatureCount": len(plan_features),

        "ParsingMs": parsing_ms,
        "NormalizationMs": normalization_ms,
        "StructuralExtractionMs": structural_extraction_ms,
        "PlanRetrievalMs": plan_retrieval_ms,
        "PlanExtractionMs": plan_extraction_ms,

        "StageTotalMs": stage_total_ms,
        "TotalPipelineMs": total_pipeline_ms,
        "UnaccountedMs": total_pipeline_ms - stage_total_ms,
    }


# --------------------------------------------------
# 3. Profile all JOB queries
# --------------------------------------------------

def main():

    query_files = sorted(QUERY_DIR.glob("*.sql"))

    if not query_files:
        raise FileNotFoundError(
            f"No SQL files found in: {QUERY_DIR}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    columns = [
        "QueryID",
        "Run",
        "QueryType",
        "TableCount",
        "Fingerprint",
        "NormalizedQuery",
        "StructuralFeatureCount",
        "PlanFeatureCount",
        "ParsingMs",
        "NormalizationMs",
        "StructuralExtractionMs",
        "PlanRetrievalMs",
        "PlanExtractionMs",
        "StageTotalMs",
        "TotalPipelineMs",
        "UnaccountedMs",
    ]

    total_measurements = 0

    print(f"Found {len(query_files)} JOB SQL queries.")
    print("Starting component-level profiling...\n")

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8",
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=columns,
        )

        writer.writeheader()

        for index, query_file in enumerate(query_files, start=1):

            query = query_file.read_text(encoding="utf-8")

            print(
                f"[{index}/{len(query_files)}] "
                f"Profiling {query_file.name}..."
            )

            for run_number in range(1, REPETITIONS + 1):

                try:
                    result = profile_query(query)

                    row = {
                        "QueryID": query_file.stem,
                        "Run": run_number,
                        **result,
                    }

                    writer.writerow(row)
                    total_measurements += 1

                except Exception as error:
                    raise RuntimeError(
                        f"Profiling failed for "
                        f"{query_file.name}, run {run_number}"
                    ) from error

            csv_file.flush()

    print("\nPROFILING COMPLETED")
    print(f"Queries: {len(query_files)}")
    print(f"Repetitions per query: {REPETITIONS}")
    print(f"Total measurements: {total_measurements}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
