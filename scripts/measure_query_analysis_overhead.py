
import csv
import time
from pathlib import Path

from src.analysis.query_analyzer import analyze_query


# --------------------------------------------------
# 1. Project paths and configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

QUERY_DIR = BASE_DIR / "datasets" / "job" / "queries" / "job"

OUTPUT_DIR = BASE_DIR / "results" / "router_analysis"

OUTPUT_FILE = OUTPUT_DIR / "query_analysis_overhead.csv"

REPETITIONS = 5


# --------------------------------------------------
# 2. Measure query analysis overhead
# --------------------------------------------------

def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    query_files = sorted(QUERY_DIR.glob("*.sql"))

    print(f"Found {len(query_files)} JOB queries.")
    print("Measuring query analysis overhead...\n")

    records = []

    for index, query_file in enumerate(query_files, start=1):

        query = query_file.read_text(encoding="utf-8")

        print(
            f"[{index}/{len(query_files)}] "
            f"Analyzing {query_file.name}..."
        )

        for run in range(1, REPETITIONS + 1):

            start_time = time.perf_counter()

            try:
                analyze_query(query)

                elapsed_ms = (
                    time.perf_counter() - start_time
                ) * 1000

                records.append({
                    "QueryID": query_file.stem,
                    "Run": run,
                    "AnalysisTimeMs": round(elapsed_ms, 4),
                    "Status": "SUCCESS"
                })

            except Exception as error:

                records.append({
                    "QueryID": query_file.stem,
                    "Run": run,
                    "AnalysisTimeMs": None,
                    "Status": f"FAILED: {error}"
                })

        print("Completed.")

    # --------------------------------------------------
    # 3. Save measurements
    # --------------------------------------------------

    fieldnames = [
        "QueryID",
        "Run",
        "AnalysisTimeMs",
        "Status"
    ]

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(records)

    successful = sum(
        1 for record in records
        if record["Status"] == "SUCCESS"
    )

    failed = len(records) - successful

    print("\nANALYSIS COMPLETE")
    print(f"Total measurements: {len(records)}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
