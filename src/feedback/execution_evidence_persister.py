
from statistics import median
from typing import Any

from psycopg.types.json import Jsonb

from src.database.connection import get_connection


EXECUTION_MODE = "optimized_experiment"
PLAN_TYPE = "optimized_experiment"


def _prepare_measurements(
    measurements: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Validate and extract optimized execution measurements."""

    if not measurements:
        raise ValueError("At least one optimized measurement is required.")

    prepared = []
    used_run_numbers = set()

    for measurement in measurements:
        run_number = measurement.get("run_number")
        plan_data = measurement.get("plan")

        if not isinstance(run_number, int) or run_number < 1:
            raise ValueError("Every measurement needs a positive run_number.")

        if run_number in used_run_numbers:
            raise ValueError(f"Duplicate run number: {run_number}")

        used_run_numbers.add(run_number)

        if not isinstance(plan_data, dict):
            raise ValueError(f"Run {run_number} has no valid plan data.")

        root_plan = plan_data.get("Plan")

        if not isinstance(root_plan, dict):
            raise ValueError(f"Run {run_number} has no valid root Plan.")

        planning_time = measurement.get("planning_time_ms")
        execution_time = measurement.get("execution_time_ms")

        if planning_time is None or execution_time is None:
            raise ValueError(f"Run {run_number} is missing timing information.")

        planning_time = float(planning_time)
        execution_time = float(execution_time)

        if planning_time < 0 or execution_time < 0:
            raise ValueError(f"Run {run_number} has negative timing values.")

        actual_rows = root_plan.get("Actual Rows")
        actual_loops = root_plan.get("Actual Loops", 1)

        rows_returned = None

        if actual_rows is not None and actual_loops is not None:
            rows_returned = round(
                float(actual_rows) * float(actual_loops)
            )

        prepared.append(
            {
                "run_number": run_number,
                "planning_time_ms": planning_time,
                "execution_time_ms": execution_time,
                "rows_returned": rows_returned,
                "buffers_hit": root_plan.get("Shared Hit Blocks"),
                "buffers_read": root_plan.get("Shared Read Blocks"),
                "plan": plan_data,
            }
        )

    return sorted(prepared, key=lambda item: item["run_number"])


def persist_optimized_evidence(
    query_id: int,
    instance_id: int,
    experiment_id: int,
    measurements: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Persist optimized execution plans and individual measurements.

    All repetitions are retained. One plan record stores the complete
    set of plan snapshots, while each repetition gets its own
    execution_measurements record.
    """

    prepared = _prepare_measurements(measurements)

    planning_times = [
        item["planning_time_ms"] for item in prepared
    ]

    execution_times = [
        item["execution_time_ms"] for item in prepared
    ]

    median_planning_time = median(planning_times)
    median_execution_time = median(execution_times)

    plan_snapshots = [
        {
            "run_number": item["run_number"],
            "plan": item["plan"],
        }
        for item in prepared
    ]

    plan_data = {
        "plan_type": PLAN_TYPE,
        "repetition_count": len(prepared),
        "snapshots": plan_snapshots,
    }

    # The complete evidence set is written in one transaction.
    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute(
                """
                INSERT INTO rao.execution_plans (
                    query_id,
                    instance_id,
                    experiment_id,
                    plan_type,
                    plan_data,
                    estimated_cost,
                    planning_time_ms,
                    execution_time_ms,
                    captured_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                RETURNING plan_id
                """,
                (
                    query_id,
                    instance_id,
                    experiment_id,
                    PLAN_TYPE,
                    Jsonb(plan_data),
                    prepared[0]["plan"]["Plan"].get("Total Cost"),
                    median_planning_time,
                    median_execution_time,
                ),
            )

            plan_id = cur.fetchone()[0]

            measurement_ids = []

            for item in prepared:
                cur.execute(
                    """
                    INSERT INTO rao.execution_measurements (
                        query_id,
                        instance_id,
                        experiment_id,
                        plan_id,
                        execution_mode,
                        planning_time_ms,
                        execution_time_ms,
                        rows_returned,
                        buffers_hit,
                        buffers_read,
                        run_number,
                        measured_at
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, CURRENT_TIMESTAMP
                    )
                    RETURNING measurement_id
                    """,
                    (
                        query_id,
                        instance_id,
                        experiment_id,
                        plan_id,
                        EXECUTION_MODE,
                        item["planning_time_ms"],
                        item["execution_time_ms"],
                        item["rows_returned"],
                        item["buffers_hit"],
                        item["buffers_read"],
                        item["run_number"],
                    ),
                )

                measurement_ids.append(cur.fetchone()[0])

    return {
        "plan_id": plan_id,
        "measurement_ids": measurement_ids,
        "measurement_count": len(measurement_ids),
        "median_planning_time_ms": median_planning_time,
        "median_execution_time_ms": median_execution_time,
    }
