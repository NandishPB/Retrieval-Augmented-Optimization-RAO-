
import csv
import json
import re
from pathlib import Path

from psycopg.types.json import Jsonb

from src.database.connection import get_connection


# =====================================================
# 1. PROJECT PATHS
# =====================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

ANALYSIS_FILE = (
    PROJECT_ROOT / "results/router_analysis/job_query_analysis.json"
)

COMBINED_FILE = (
    PROJECT_ROOT / "results/router_analysis/job_router_research_dataset.csv"
)

AUTOMATED_RUNS_FILE = (
    PROJECT_ROOT
    / "results/baseline_automated/final_extraction_2026-12-06/baseline_runs.csv"
)

MANUAL_BASELINE_DIR = PROJECT_ROOT / "results/baseline"


# =====================================================
# 2. HELPER FUNCTIONS
# =====================================================

def to_number(value):
    """Convert a CSV value to a number, or None if unavailable."""
    if value is None or str(value).strip() == "":
        return None

    return float(value)


def to_integer(value):
    """Convert a numeric value to an integer, or None."""
    number = to_number(value)
    return round(number) if number is not None else None


def read_manual_run(run_number):
    """Extract measurements from a manual PostgreSQL output file."""

    file_path = (
        MANUAL_BASELINE_DIR / f"job_1a_run_{run_number}.txt"
    )

    content = file_path.read_text(encoding="utf-16")

    def extract(pattern):
        match = re.search(pattern, content)
        return float(match.group(1)) if match else None

    return {
        "run_number": run_number,
        "planning_time_ms": extract(
            r'"Planning Time":\s*([\d.]+)'
        ),
        "execution_time_ms": extract(
            r'"Execution Time":\s*([\d.]+)'
        ),
        "rows_returned": to_integer(
            extract(r'"Actual Rows":\s*([\d.]+)')
        ),
        "buffers_hit": to_integer(
            extract(r'"Shared Hit Blocks":\s*(\d+)')
        ),
        "buffers_read": to_integer(
            extract(r'"Shared Read Blocks":\s*(\d+)')
        ),
    }


# =====================================================
# 3. LOAD SOURCE FILES
# =====================================================

def load_source_data():

    with open(ANALYSIS_FILE, encoding="utf-8") as file:
        analysis_data = json.load(file)

    with open(COMBINED_FILE, newline="", encoding="utf-8-sig") as file:
        combined_records = list(csv.DictReader(file))

    with open(AUTOMATED_RUNS_FILE, newline="", encoding="utf-8-sig") as file:
        automated_runs = list(csv.DictReader(file))

    query_records = analysis_data["results"]

    if len(query_records) != 113:
        raise ValueError(
            f"Expected 113 query records, found {len(query_records)}"
        )

    if len(combined_records) != 113:
        raise ValueError(
            f"Expected 113 combined records, found {len(combined_records)}"
        )

    if len(automated_runs) != 553:
        raise ValueError(
            f"Expected 553 automated measurements, found {len(automated_runs)}"
        )

    return query_records, combined_records, automated_runs


# =====================================================
# 4. INSERT QUERY TEMPLATE
# =====================================================

def insert_query_template(cur, analysis):

    cur.execute(
        """
        INSERT INTO rao.queries (
            fingerprint,
            normalized_query,
            query_type,
            structural_features
        )
        VALUES (%s, %s, %s, %s)

        ON CONFLICT (fingerprint)
        DO UPDATE SET
            last_seen_at = CURRENT_TIMESTAMP

        RETURNING query_id;
        """,
        (
            analysis["fingerprint"],
            analysis["normalized_query"],
            analysis["query_type"],
            Jsonb(analysis["structural_features"]),
        ),
    )

    return cur.fetchone()[0]


# =====================================================
# 5. INSERT QUERY INSTANCE
# =====================================================

def insert_query_instance(cur, query_id, query_file, raw_query):

    source_query_id = Path(query_file).stem

    cur.execute(
        """
        INSERT INTO rao.query_instances (
            query_id,
            source_workload,
            source_query_id,
            raw_query
        )
        VALUES (%s, %s, %s, %s)

        ON CONFLICT (source_workload, source_query_id)
        DO UPDATE SET
            query_id = EXCLUDED.query_id,
            raw_query = EXCLUDED.raw_query

        RETURNING instance_id;
        """,
        (
            query_id,
            "JOB",
            source_query_id,
            raw_query,
        ),
    )

    return cur.fetchone()[0]


# =====================================================
# 6. INSERT ESTIMATED EXECUTION PLAN
# =====================================================

def insert_estimated_plan(cur, instance_id, plan_features):

    cur.execute(
        """
        INSERT INTO rao.execution_plans (
            instance_id,
            query_id,
            plan_type,
            plan_data,
            estimated_cost
        )
        SELECT
            %s,
            query_id,
            %s,
            %s,
            %s
        FROM rao.query_instances
        WHERE instance_id = %s

        ON CONFLICT (instance_id, plan_type)
        WHERE instance_id IS NOT NULL
        DO UPDATE SET
            plan_data = EXCLUDED.plan_data,
            estimated_cost = EXCLUDED.estimated_cost,
            captured_at = CURRENT_TIMESTAMP

        RETURNING plan_id;
        """,
        (
            instance_id,
            "estimated_baseline",
            Jsonb(plan_features),
            plan_features["total_cost"],
            instance_id,
        ),
    )

    return cur.fetchone()[0]


# =====================================================
# 7. INSERT EXECUTION MEASUREMENT
# =====================================================


def insert_measurement(
    cur,
    instance_id,
    execution_mode,
    run_number,
    planning_time_ms,
    execution_time_ms,
    rows_returned,
    buffers_hit,
    buffers_read,
):

    cur.execute(
        """
        INSERT INTO rao.execution_measurements (
            query_id,
            instance_id,
            execution_mode,
            run_number,
            planning_time_ms,
            execution_time_ms,
            rows_returned,
            buffers_hit,
            buffers_read
        )
        SELECT
            qi.query_id,
            qi.instance_id,
            %s, %s, %s, %s, %s, %s, %s
        FROM rao.query_instances AS qi
        WHERE qi.instance_id = %s

        ON CONFLICT (
            instance_id,
            execution_mode,
            run_number
        )
        WHERE instance_id IS NOT NULL
          AND execution_mode IS NOT NULL
          AND run_number IS NOT NULL

        DO UPDATE SET
            planning_time_ms = EXCLUDED.planning_time_ms,
            execution_time_ms = EXCLUDED.execution_time_ms,
            rows_returned = EXCLUDED.rows_returned,
            buffers_hit = EXCLUDED.buffers_hit,
            buffers_read = EXCLUDED.buffers_read,
            measured_at = CURRENT_TIMESTAMP;
        """,
        (
            execution_mode,
            run_number,
            planning_time_ms,
            execution_time_ms,
            rows_returned,
            buffers_hit,
            buffers_read,
            instance_id,
        ),
    )

    if cur.rowcount != 1:
        raise ValueError(
            f"Could not insert measurement for instance {instance_id}"
        )


# =====================================================
# 8. VALIDATE BASELINE COVERAGE
# =====================================================

def validate_baseline_coverage(
    combined_records,
    automated_runs,
    query_records,
):

    combined_ids = {
        row["QueryID"].strip()
        for row in combined_records
        if row.get("QueryID")
    }

    automated_ids = {
        row["QueryID"].strip()
        for row in automated_runs
    }

    expected_ids = {
        Path(row["query_file"]).stem
        for row in query_records
    }

    if combined_ids != expected_ids:
        raise ValueError("Combined dataset query IDs do not match JOB queries.")

    if not automated_ids.issubset(expected_ids):
        raise ValueError("Automated baseline contains an unknown query ID.")

    unavailable = {
        row["QueryID"].strip()
        for row in combined_records
        if row.get("BaselineAvailable", "").lower() == "false"
    }

    if unavailable != {"30a"}:
        raise ValueError(
            f"Unexpected unavailable baseline queries: {unavailable}"
        )

    return combined_ids, automated_ids


# =====================================================
# 9. MAIN LOADING PROCESS
# =====================================================

def load_rao_knowledge_base():

    query_records, combined_records, automated_runs = load_source_data()

    combined_ids, automated_ids = validate_baseline_coverage(
        combined_records,
        automated_runs,
        query_records,
    )

    # Map each JOB query ID to its instance ID.
    instance_ids = {}

    template_ids = set()

    # -------------------------------------------------
    # Connect to PostgreSQL
    # -------------------------------------------------

    with get_connection() as conn:

        with conn.cursor() as cur:

            # -----------------------------------------
            # A. Load all query templates and instances
            # -----------------------------------------

            print("\nLoading JOB query templates and instances...")

            for record in query_records:

                if record["status"] != "success":
                    raise ValueError(
                        f"Query analysis failed: {record['query_file']}"
                    )

                analysis = record["analysis"]

                query_id = insert_query_template(cur, analysis)

                instance_id = insert_query_instance(
                    cur,
                    query_id,
                    record["query_file"],
                    analysis["query"],
                )

                query_name = Path(record["query_file"]).stem

                instance_ids[query_name] = instance_id
                template_ids.add(query_id)

                # Store the estimated PostgreSQL plan.
                insert_estimated_plan(
                    cur,
                    instance_id,
                    analysis["plan_features"],
                )

            print("Query instances loaded:", len(instance_ids))
            print("Distinct query templates:", len(template_ids))
            print("Estimated plans loaded:", len(query_records))

            # -----------------------------------------
            # B. Load automated baseline measurements
            # -----------------------------------------

            print("\nLoading automated baseline measurements...")

            automated_count = 0

            for row in automated_runs:

                query_name = row["QueryID"].strip()
                instance_id = instance_ids[query_name]

                insert_measurement(
                    cur=cur,
                    instance_id=instance_id,
                    execution_mode="automated_baseline",
                    run_number=int(row["RunNumber"]),
                    planning_time_ms=to_number(row["PlanningTimeMs"]),
                    execution_time_ms=to_number(row["ExecutionTimeMs"]),
                    rows_returned=to_integer(row["ActualRows"]),
                    buffers_hit=to_integer(row["SharedHitBlocks"]),
                    buffers_read=to_integer(row["SharedReadBlocks"]),
                )

                automated_count += 1

            print("Automated measurements loaded:", automated_count)

            # -----------------------------------------
            # C. Load manual 1a measurements
            # -----------------------------------------

            print("\nLoading manual baseline measurements for 1a...")

            manual_count = 0
            instance_id = instance_ids["1a"]

            for run_number in range(1, 6):

                measurement = read_manual_run(run_number)

                if (
                    measurement["planning_time_ms"] is None
                    or measurement["execution_time_ms"] is None
                ):
                    raise ValueError(
                        f"Invalid manual measurement: 1a run {run_number}"
                    )

                insert_measurement(
                    cur=cur,
                    instance_id=instance_id,
                    execution_mode="manual_baseline",
                    run_number=run_number,
                    planning_time_ms=measurement["planning_time_ms"],
                    execution_time_ms=measurement["execution_time_ms"],
                    rows_returned=measurement["rows_returned"],
                    buffers_hit=measurement["buffers_hit"],
                    buffers_read=measurement["buffers_read"],
                )

                manual_count += 1

            print("Manual measurements loaded:", manual_count)

            # -----------------------------------------
            # D. Final database counts
            # -----------------------------------------

            cur.execute("SELECT COUNT(*) FROM rao.queries")
            template_count = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM rao.query_instances")
            instance_count = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM rao.execution_plans")
            plan_count = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM rao.execution_measurements")
            measurement_count = cur.fetchone()[0]

    # Connection transaction has committed successfully here.

    print("\n========== RAO KNOWLEDGE BASE LOADING COMPLETE ==========")
    print("Query templates:", template_count)
    print("Query instances:", instance_count)
    print("Estimated plans:", plan_count)
    print("Automated measurements loaded:", automated_count)
    print("Manual measurements loaded:", manual_count)
    print("Total measurements loaded this run:", automated_count + manual_count)
    print("Total measurements in database:", measurement_count)

    if instance_count < 113 or plan_count < 113:
        raise RuntimeError("Unexpected query instance or plan count.")

    if automated_count + manual_count != 558:
        raise RuntimeError("Expected 558 baseline measurements.")

    if "30a" not in instance_ids:
        raise RuntimeError("JOB query 30a is missing.")


if __name__ == "__main__":
    load_rao_knowledge_base()
