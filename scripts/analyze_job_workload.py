
import csv
import json
from pathlib import Path

from src.analysis.query_analyzer import analyze_query


# --------------------------------------------------
# 1. Resolve project paths
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

JOB_QUERY_DIR = (
    PROJECT_ROOT / "datasets" / "job" / "queries" / "job"
)

OUTPUT_DIR = (
    PROJECT_ROOT / "results" / "router_analysis"
)

JSON_OUTPUT = OUTPUT_DIR / "job_query_analysis.json"
CSV_OUTPUT = OUTPUT_DIR / "job_query_features.csv"


# --------------------------------------------------
# 2. Define CSV feature columns
# --------------------------------------------------

CSV_COLUMNS = [
    "query_file",
    "status",
    "fingerprint",
    "query_type",
    "tables",
    "table_count",
    "join_count",
    "predicate_count",
    "filter_predicate_count",
    "join_condition_count",
    "subquery_count",
    "aggregation_count",
    "has_group_by",
    "has_order_by",
    "has_limit",
    "node_type",
    "startup_cost",
    "total_cost",
    "estimated_rows",
    "estimated_width",
    "total_node_count",
    "scan_node_count",
    "join_node_count",
    "scan_types",
    "join_types",
    "maximum_plan_depth",
    "parallel_aware_node_count",
    "relations_accessed",
    "error"
]


# --------------------------------------------------
# 3. Analyze all JOB queries
# --------------------------------------------------

def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    query_files = sorted(JOB_QUERY_DIR.glob("*.sql"))

    if not query_files:
        raise FileNotFoundError(
            f"No SQL files found in: {JOB_QUERY_DIR}"
        )

    print(f"Found {len(query_files)} JOB SQL queries.")
    print("Starting workload analysis...\n")

    analysis_results = []
    csv_records = []

    successful = 0
    failed = 0

    for index, query_file in enumerate(query_files, start=1):

        print(
            f"[{index}/{len(query_files)}] "
            f"Analyzing {query_file.name}...",
            end=" "
        )

        try:

            query = query_file.read_text(encoding="utf-8")

            result = analyze_query(query)

            # Store complete analysis result.
            analysis_results.append({
                "query_file": query_file.name,
                "status": "success",
                "analysis": result
            })

            structural = result["structural_features"]
            plan = result["plan_features"]

            # Flatten features for CSV.
            record = {
                "query_file": query_file.name,
                "status": "success",
                "fingerprint": result["fingerprint"],
                "query_type": result["query_type"],

                "tables": ";".join(structural["tables"]),
                "table_count": structural["table_count"],
                "join_count": structural["join_count"],
                "predicate_count": structural["predicate_count"],
                "filter_predicate_count": structural[
                    "filter_predicate_count"
                ],
                "join_condition_count": structural[
                    "join_condition_count"
                ],
                "subquery_count": structural["subquery_count"],
                "aggregation_count": structural[
                    "aggregation_count"
                ],
                "has_group_by": structural["has_group_by"],
                "has_order_by": structural["has_order_by"],
                "has_limit": structural["has_limit"],

                "node_type": plan["node_type"],
                "startup_cost": plan["startup_cost"],
                "total_cost": plan["total_cost"],
                "estimated_rows": plan["estimated_rows"],
                "estimated_width": plan["estimated_width"],
                "total_node_count": plan["total_node_count"],
                "scan_node_count": plan["scan_node_count"],
                "join_node_count": plan["join_node_count"],
                "scan_types": ";".join(plan["scan_types"]),
                "join_types": ";".join(plan["join_types"]),
                "maximum_plan_depth": plan["maximum_plan_depth"],
                "parallel_aware_node_count": plan[
                    "parallel_aware_node_count"
                ],
                "relations_accessed": ";".join(
                    plan["relations_accessed"]
                ),
                "error": ""
            }

            csv_records.append(record)

            successful += 1
            print("SUCCESS")

        except Exception as error:

            error_message = str(error)

            analysis_results.append({
                "query_file": query_file.name,
                "status": "failed",
                "error": error_message
            })

            csv_records.append({
                "query_file": query_file.name,
                "status": "failed",
                "error": error_message
            })

            failed += 1
            print(f"FAILED: {error_message}")


    # --------------------------------------------------
    # 4. Save complete JSON results
    # --------------------------------------------------

    output_data = {
        "workload": "JOB",
        "total_queries": len(query_files),
        "successful_queries": successful,
        "failed_queries": failed,
        "results": analysis_results
    }

    with JSON_OUTPUT.open("w", encoding="utf-8") as file:
        json.dump(output_data, file, indent=4)


    # --------------------------------------------------
    # 5. Save flattened CSV features
    # --------------------------------------------------

    with CSV_OUTPUT.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=CSV_COLUMNS
        )

        writer.writeheader()
        writer.writerows(csv_records)


    # --------------------------------------------------
    # 6. Display summary
    # --------------------------------------------------

    print("\n========== WORKLOAD ANALYSIS SUMMARY ==========")

    print(f"Total queries     : {len(query_files)}")
    print(f"Successful        : {successful}")
    print(f"Failed            : {failed}")

    print(f"\nJSON output       : {JSON_OUTPUT}")
    print(f"CSV output        : {CSV_OUTPUT}")

    print("\nWorkload analysis completed.")


if __name__ == "__main__":
    main()
