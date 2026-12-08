
from typing import Any, Literal

from psycopg.types.json import Jsonb

from src.database.connection import get_connection


ExperimentStatus = Literal[
    "completed",
    "failed",
    "rolled_back",
    "not_executable",
]

ExperimentDecision = Literal[
    "accepted",
    "rejected",
    "inconclusive",
    "not_applicable",
]


def create_experiment(
    recommendation_id: int,
    query_id: int,
    experiment_type: str,
    instance_id: int | None = None,
) -> int:
    """
    Create an experiment record before optimization execution.

    The experiment starts in the eligible state.
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO rao.optimization_experiments (
                    recommendation_id,
                    query_id,
                    instance_id,
                    experiment_type,
                    execution_status,
                    decision,
                    rollback_performed
                )
                VALUES (%s, %s, %s, %s, 'eligible', 'not_applicable', FALSE)
                RETURNING experiment_id
                """,
                (
                    recommendation_id,
                    query_id,
                    instance_id,
                    experiment_type,
                ),
            )

            experiment_id = cur.fetchone()[0]

    return experiment_id


def mark_experiment_running(experiment_id: int) -> None:
    """Move an eligible experiment into the running state."""

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE rao.optimization_experiments
                SET execution_status = 'running',
                    started_at = CURRENT_TIMESTAMP
                WHERE experiment_id = %s
                  AND execution_status = 'eligible'
                RETURNING experiment_id
                """,
                (experiment_id,),
            )

            if cur.fetchone() is None:
                raise ValueError(
                    f"Experiment {experiment_id} does not exist "
                    "or is not eligible to run."
                )


def finalize_experiment(
    experiment_id: int,
    execution_status: ExperimentStatus,
    decision: ExperimentDecision,
    rollback_performed: bool,
    baseline_summary: dict[str, Any] | None = None,
    optimized_summary: dict[str, Any] | None = None,
    validation_summary: dict[str, Any] | None = None,
    error_message: str | None = None,
    index_creation_time_ms: float | None = None,
) -> None:
    """
    Store the final execution outcome and associated summaries.

    Also stores the measured index creation time when available.
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE rao.optimization_experiments
                SET execution_status = %s,
                    decision = %s,
                    rollback_performed = %s,
                    index_creation_time_ms = %s,
                    baseline_summary = %s,
                    optimized_summary = %s,
                    validation_summary = %s,
                    error_message = %s,
                    completed_at = CURRENT_TIMESTAMP
                WHERE experiment_id = %s
                  AND execution_status = 'running'
                RETURNING experiment_id
                """,
                (
                    execution_status,
                    decision,
                    rollback_performed,
                    index_creation_time_ms,
                    Jsonb(baseline_summary)
                    if baseline_summary is not None
                    else None,
                    Jsonb(optimized_summary)
                    if optimized_summary is not None
                    else None,
                    Jsonb(validation_summary)
                    if validation_summary is not None
                    else None,
                    error_message,
                    experiment_id,
                ),
            )

            if cur.fetchone() is None:
                raise ValueError(
                    f"Experiment {experiment_id} does not exist "
                    "or is not currently running."
                )
