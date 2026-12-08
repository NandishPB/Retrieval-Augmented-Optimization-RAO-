
import json
from typing import Any

import sqlglot
from sqlglot.errors import ParseError
from psycopg import sql

from src.database.connection import get_connection
from src.execution.index_executor import inspect_index_candidate

from uuid import uuid4

MIN_REPETITIONS = 3

STATEMENT_TIMEOUT_MS = 180_000
LOCK_TIMEOUT_MS = 10_000


def _validate_select_query(query: str) -> tuple[bool, str]:
    """Accept exactly one SELECT statement."""

    if not isinstance(query, str) or not query.strip():
        return False, "Query is empty."

    try:
        statements = [
            statement
            for statement in sqlglot.parse(query, read="postgres")
            if statement is not None
        ]

        if len(statements) != 1:
            return False, "Exactly one SQL statement is required."

        if statements[0].key.upper() != "SELECT":
            return False, "Only SELECT statements are supported."

        # Reject data-modifying CTEs, SELECT INTO, and locking clauses.
        unsafe_node_types = {
            "INSERT",
            "UPDATE",
            "DELETE",
            "MERGE",
            "INTO",
            "LOCK",
        }

        for node in statements[0].walk():
            if node.key.upper() in unsafe_node_types:
                return False, (
                    "Queries containing data modifications, "
                    "SELECT INTO, or locking clauses are not supported."
                )

        return True, "SELECT query validation passed."

    except ParseError as exc:
        return False, f"SQL parsing failed: {exc}"


def _extract_explain_result(result: Any) -> dict[str, Any]:
    """Extract PostgreSQL JSON EXPLAIN output."""

    if not result or not result[0]:
        raise ValueError("PostgreSQL returned an empty EXPLAIN result.")

    explain_data = result[0]

    if isinstance(explain_data, str):
        explain_data = json.loads(explain_data)

    if (
        not isinstance(explain_data, list)
        or not explain_data
        or not isinstance(explain_data[0], dict)
    ):
        raise ValueError("Unexpected PostgreSQL EXPLAIN structure.")

    root_plan = explain_data[0].get("Plan")

    if not isinstance(root_plan, dict):
        raise ValueError("EXPLAIN result has no valid root Plan.")

    planning_time = explain_data[0].get("Planning Time")
    execution_time = explain_data[0].get("Execution Time")

    if planning_time is None or execution_time is None:
        raise ValueError("EXPLAIN ANALYZE timing information is missing.")

    return {
        "planning_time_ms": float(planning_time),
        "execution_time_ms": float(execution_time),
        "total_time_ms": float(planning_time) + float(execution_time),
        "plan": explain_data[0],
    }


def run_transactional_index_experiment(
    candidate_sql: str,
    original_query: str,
    repetitions: int = MIN_REPETITIONS,
) -> dict[str, Any]:
    """
    Test an index inside a transaction and always roll it back.

    No experimental index is permanently retained.

    This function is intended for trusted, read-only benchmark
    SELECT queries. It does not provide a security sandbox for
    arbitrary SQL or user-defined functions.
    """

    if repetitions < MIN_REPETITIONS:
        return {
            "status": "rejected",
            "reason": (
                f"At least {MIN_REPETITIONS} repetitions are required."
            ),
        }

    # -----------------------------------------------------
    # Step 1: Validate original SELECT query
    # -----------------------------------------------------

    query_valid, query_message = _validate_select_query(
        original_query
    )

    if not query_valid:
        return {
            "status": "rejected",
            "reason": query_message,
        }

    # -----------------------------------------------------
    # Step 2: Inspect candidate index
    # -----------------------------------------------------

    inspection = inspect_index_candidate(candidate_sql)

    if inspection["status"] != "safe":
        return {
            "status": "rejected",
            "reason": "Index candidate failed database inspection.",
            "inspection": inspection,
        }

    target = inspection["target"]

    connection = None
    transaction_started = False
    rollback_performed = False

    measurements = []
    index_creation_time_ms = None

    try:
        # -------------------------------------------------
        # Step 3: Open database transaction
        # -------------------------------------------------

        connection = get_connection()

        with connection.cursor() as cursor:

            # Start the experiment with explicit safeguards.
            cursor.execute("BEGIN")
            transaction_started = True

            cursor.execute(
                "SELECT set_config('statement_timeout', %s, true)",
                (f"{STATEMENT_TIMEOUT_MS}ms",),
            )

            cursor.execute(
                "SELECT set_config('lock_timeout', %s, true)",
                (f"{LOCK_TIMEOUT_MS}ms",),
            )
            # -------------------------------------------------
            # Step 4: Create experimental index
            # -------------------------------------------------

            create_index_statement = sql.SQL(
                "CREATE INDEX {} ON {}.{} ({})"
            ).format(
                sql.Identifier(
                    f"rao_exp_{uuid4().hex[:16]}"
                ),
                sql.Identifier(target["schema_name"]),
                sql.Identifier(target["table_name"]),
                sql.Identifier(target["column_name"]),
            )

            import time

            start = time.perf_counter()

            cursor.execute(create_index_statement)

            index_creation_time_ms = (
                time.perf_counter() - start
            ) * 1000

            # -------------------------------------------------
            # Step 5: Measure optimized query
            # -------------------------------------------------

            explain_statement = (
                "EXPLAIN (ANALYZE, BUFFERS, SETTINGS, "
                "TIMING OFF, FORMAT JSON) "
                + original_query
            )

            for run_number in range(1, repetitions + 1):

                cursor.execute(explain_statement)

                measurement = _extract_explain_result(
                    cursor.fetchone()
                )

                measurement["run_number"] = run_number
                measurements.append(measurement)

            # -------------------------------------------------
            # Step 6: Roll back experimental changes
            # -------------------------------------------------

            connection.rollback()
            rollback_performed = True
            transaction_started = False

        return {
            "status": "completed",
            "target": target,
            "repetitions": repetitions,
            "index_creation_time_ms": index_creation_time_ms,
            "measurements": measurements,
            "rollback_performed": rollback_performed,
            "index_persisted": False,
        }

    except Exception as exc:

        if connection is not None and transaction_started:
            try:
                connection.rollback()
                rollback_performed = True
                transaction_started = False
            except Exception:
                pass

        return {
            "status": "failed",
            "target": target,
            "measurements": measurements,
            "index_creation_time_ms": index_creation_time_ms,
            "rollback_performed": rollback_performed,
            "index_persisted": None if not rollback_performed else False,
            "error": str(exc),
        }

    finally:
        if connection is not None:
            connection.close()
