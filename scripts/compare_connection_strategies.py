
import csv
import json
import time
from pathlib import Path

from src.database.connection import get_connection
from src.analysis.sql_parser import parse_sql, get_query_type


# --------------------------------------------------
# 1. Paths and configuration
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

QUERY_DIR = PROJECT_ROOT / "datasets" / "job" / "queries" / "job"

OUTPUT_DIR = PROJECT_ROOT / "results" / "router_analysis"

OUTPUT_FILE = OUTPUT_DIR / "connection_strategy_comparison.csv"

REPETITIONS = 3


# --------------------------------------------------
# 2. Prepare EXPLAIN statements
# --------------------------------------------------

def prepare_explain_query(query):

    expression = parse_sql(query)

    if get_query_type(expression) != "SELECT":
        raise ValueError("Only SELECT queries are supported.")

    validated_query = expression.sql(dialect="postgres")

    return f"EXPLAIN (FORMAT JSON) {validated_query}"


# --------------------------------------------------
# 3. Execute EXPLAIN using an existing connection
# --------------------------------------------------

def execute_explain(conn, explain_query):

    start = time.perf_counter()

    with conn.cursor() as cur:
        cur.execute(explain_query)
        result = cur.fetchone()

    execution_ms = (time.perf_counter() - start) * 1000

    plan_data = result[0]

    if isinstance(plan_data, str):
        plan_data = json.loads(plan_data)

    return execution_ms, plan_data[0]


# --------------------------------------------------
# 4. Approach A: New connection for every query
# --------------------------------------------------

def measure_new_connection(explain_query):

    connection_start = time.perf_counter()

    with get_connection() as conn:

        connection_ms = (
            time.perf_counter() - connection_start
        ) * 1000

        explain_ms, plan = execute_explain(
            conn,
            explain_query
        )

    return connection_ms, explain_ms, plan


# --------------------------------------------------
# 5. Main experiment
# --------------------------------------------------

def main():

    query_files = sorted(QUERY_DIR.glob("*.sql"))

    if not query_files:
        raise FileNotFoundError("No JOB queries found.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    records = []

    print(f"Found {len(query_files)} JOB queries.")
    print("Starting connection strategy comparison...\n")

    # Prepare queries once, outside the timed measurements.
    prepared_queries = []

    for query_file in query_files:

        query = query_file.read_text(encoding="utf-8")

        prepared_queries.append({
            "query_id": query_file.stem,
            "explain_query": prepare_explain_query(query),
        })

    # Warm up database connection and EXPLAIN.
    with get_connection() as conn:
        execute_explain(
            conn,
            prepared_queries[0]["explain_query"]
        )

    # --------------------------------------------------
    # Approach A: New connection per query
    # --------------------------------------------------

    print("Measuring Approach A: New connection per query")

    for item in prepared_queries:

        for run_number in range(1, REPETITIONS + 1):

            connection_ms, explain_ms, plan = (
                measure_new_connection(item["explain_query"])
            )

            records.append({
                "QueryID": item["query_id"],
                "Run": run_number,
                "Strategy": "NewConnection",
                "ConnectionMs": connection_ms,
                "ExplainRoundTripMs": explain_ms,
                "TotalMs": connection_ms + explain_ms,
            })

    # --------------------------------------------------
    # Approach B: Reuse one connection
    # --------------------------------------------------

    print("Measuring Approach B: Reused connection")

    for run_number in range(1, REPETITIONS + 1):

        with get_connection() as conn:

            for item in prepared_queries:

                explain_ms, plan = execute_explain(
                    conn,
                    item["explain_query"]
                )

                records.append({
                    "QueryID": item["query_id"],
                    "Run": run_number,
                    "Strategy": "ReusedConnection",
                    "ConnectionMs": 0.0,
                    "ExplainRoundTripMs": explain_ms,
                    "TotalMs": explain_ms,
                })

    # --------------------------------------------------
    # Save results
    # --------------------------------------------------

    columns = [
        "QueryID",
        "Run",
        "Strategy",
        "ConnectionMs",
        "ExplainRoundTripMs",
        "TotalMs",
    ]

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
        writer.writerows(records)

    print("\nEXPERIMENT COMPLETED")
    print(f"Queries: {len(query_files)}")
    print(f"Repetitions: {REPETITIONS}")
    print(f"Measurements: {len(records)}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
