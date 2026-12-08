
from statistics import median
from typing import Any

from src.database.connection import get_connection

from src.execution.execution_manager import execute_recommendation

from src.feedback.recommendation_persister import (
    persist_recommendations,
)
from src.feedback.experiment_persister import (
    create_experiment,
    mark_experiment_running,
    finalize_experiment,
)
from src.feedback.execution_evidence_persister import (
    persist_optimized_evidence,
)

from src.validation.applicability import (
    get_validation_applicability,
)
from src.validation.sql_validator import validate_sql
from src.validation.validation_engine import (
    persist_validation_result,
)


def _make_check(
    status: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a consistent validation-check result."""

    return {
        "status": status,
        "message": message,
        "details": details or {},
    }


def _get_baseline_measurements(
    query_id: int,
    instance_id: int,
) -> list[dict[str, Any]]:
    """
    Retrieve baseline measurements for one exact query instance.

    Only automated and manual baseline measurements are considered.
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    planning_time_ms,
                    execution_time_ms
                FROM rao.execution_measurements
                WHERE query_id = %s
                  AND instance_id = %s
                  AND execution_mode IN (
                      'automated_baseline',
                      'manual_baseline'
                  )
                  AND planning_time_ms IS NOT NULL
                  AND execution_time_ms IS NOT NULL
                ORDER BY run_number NULLS LAST, measured_at
                """,
                (query_id, instance_id),
            )

            rows = cur.fetchall()

    measurements = [
        {
            "planning_time_ms": float(row[0]),
            "execution_time_ms": float(row[1]),
        }
        for row in rows
    ]

    if len(measurements) < 3:
        raise ValueError(
            "At least three baseline measurements are required "
            f"for query_id={query_id}, instance_id={instance_id}. "
            f"Found {len(measurements)}."
        )

    return measurements


def _build_baseline_summary(
    measurements: list[dict[str, Any]],
) -> dict[str, Any]:
    """Summarize baseline measurements using medians."""

    return {
        "measurement_count": len(measurements),
        "median_planning_time_ms": median(
            item["planning_time_ms"] for item in measurements
        ),
        "median_execution_time_ms": median(
            item["execution_time_ms"] for item in measurements
        ),
    }


def _determine_validation_status(
    checks: dict[str, dict[str, Any]],
    applicability: dict[str, bool],
) -> str:
    """Determine the overall result using applicable checks only."""

    applicable_checks = [
        checks[name]
        for name, is_applicable in applicability.items()
        if is_applicable
    ]

    if not applicable_checks:
        return "not_executable"

    if any(
        check["status"] in ("failed", "error")
        for check in applicable_checks
    ):
        return "rejected"

    if all(
        check["status"] == "passed"
        for check in applicable_checks
    ):
        return "validated"

    return "inconclusive"


def _find_selected_recommendation(
    supervisor_result: dict[str, Any],
    persisted_recommendations: list[dict[str, Any]],
    selected_recommendation: dict[str, Any],
    selected_agent_name: str | None,
) -> dict[str, Any]:
    """
    Match the selected recommendation to its persisted database ID.

    The persister and this function traverse agent recommendations
    in the same order.
    """

    matches = []

    persisted_index = 0

    for agent_result in supervisor_result["agent_results"]:
        agent_name = agent_result["agent_name"]

        for recommendation in agent_result["recommendations"]:
            if (
                recommendation == selected_recommendation
                and (
                    selected_agent_name is None
                    or agent_name == selected_agent_name
                )
            ):
                matches.append(
                    persisted_recommendations[persisted_index]
                )

            persisted_index += 1

    if not matches:
        raise ValueError(
            "The selected recommendation was not found in "
            "the supervisor result."
        )

    if len(matches) > 1:
        raise ValueError(
            "The selected recommendation matches multiple agents. "
            "Provide recommendation_agent_name to identify it."
        )

    return matches[0]


def _build_index_validation_result(
    recommendation: dict[str, Any],
    experiment: dict[str, Any],
    performance_check: dict[str, Any],
    experiment_id: int,
) -> dict[str, Any]:
    """
    Build validation evidence for a completed index experiment.

    Semantic equivalence is not applicable because index creation
    does not modify the original SQL query.
    """

    sql = recommendation["proposed_change"]["sql"]
    sql_check = validate_sql(sql)

    semantic_check = _make_check(
        "not_applicable",
        "Semantic equivalence is not applicable to index creation "
        "because the original SQL query is not rewritten.",
    )

    optimized_measurements = experiment["measurements"]

    plan_check = _make_check(
        "passed",
        "PostgreSQL successfully completed EXPLAIN ANALYZE "
        "for all optimized experiment repetitions.",
        {
            "repetition_count": len(optimized_measurements),
            "plan_snapshots_available": all(
                isinstance(item.get("plan"), dict)
                for item in optimized_measurements
            ),
        },
    )

    checks = {
        "sql": sql_check,
        "semantic": semantic_check,
        "plan": plan_check,
        "performance": performance_check,
    }

    applicability = get_validation_applicability(
        "index_creation"
    )

    overall_status = _determine_validation_status(
        checks,
        applicability,
    )

    performance_details = performance_check.get("details", {})

    regression_detected = performance_details.get(
        "regression_detected"
    )

    return {
        "sql_validation": sql_check,
        "semantic_validation": semantic_check,
        "plan_validation": plan_check,
        "performance_validation": performance_check,
        "overall_status": overall_status,
        "regression_detected": regression_detected,
        "validation_summary": (
            "Index creation experiment validation: "
            f"{overall_status}."
        ),
        "validation_details": {
            "recommendation_type": "index_creation",
            "experiment_id": experiment_id,
            "applicability": applicability,
            "proposed_change": recommendation.get(
                "proposed_change"
            ),
            "experiment_repetitions": len(
                optimized_measurements
            ),
            "index_persisted": experiment.get(
                "index_persisted"
            ),
            "rollback_performed": experiment.get(
                "rollback_performed"
            ),
        },
    }


def _decision_from_validation_status(
    validation_status: str,
) -> str:
    """Map validation outcomes to experiment decisions."""

    if validation_status == "validated":
        return "accepted"

    if validation_status == "rejected":
        return "rejected"

    if validation_status == "not_executable":
        return "not_applicable"

    return "inconclusive"


def run_feedback_pipeline(
    context: Any,
    supervisor_result: dict[str, Any],
    original_query: str,
    instance_id: int | None = None,
    recommendation_to_execute: dict[str, Any] | None = None,
    recommendation_agent_name: str | None = None,
    repetitions: int = 3,
) -> dict[str, Any]:
    """
    Persist supervisor recommendations and optionally execute
    one explicitly selected recommendation.

    No recommendation is executed automatically.

    Execution requires:
      - An explicitly selected recommendation.
      - The corresponding query instance ID.
      - At least three baseline measurements for that instance.

    Experimental indexes are created transactionally and rolled back.
    """

    if repetitions < 3:
        raise ValueError(
            "At least three experiment repetitions are required."
        )

    # ---------------------------------------------------------
    # 1. Persist all supervisor recommendations
    # ---------------------------------------------------------

    persisted_recommendations = persist_recommendations(
        context,
        supervisor_result,
    )

    result = {
        "status": "recommendations_persisted",
        "recommendations": persisted_recommendations,
        "experiment": None,
    }

    if not persisted_recommendations:
        return result

    # Safe default: do not execute anything unless explicitly selected.
    if recommendation_to_execute is None:
        return result

    if instance_id is None:
        raise ValueError(
            "instance_id is required when executing a recommendation."
        )

    # ---------------------------------------------------------
    # 2. Identify the selected persisted recommendation
    # ---------------------------------------------------------

    selected_record = _find_selected_recommendation(
        supervisor_result=supervisor_result,
        persisted_recommendations=persisted_recommendations,
        selected_recommendation=recommendation_to_execute,
        selected_agent_name=recommendation_agent_name,
    )

    recommendation_id = selected_record["recommendation_id"]
    query_id = selected_record["query_id"]

    # ---------------------------------------------------------
    # 3. Retrieve baseline measurements for this instance
    # ---------------------------------------------------------

    baseline_measurements = _get_baseline_measurements(
        query_id=query_id,
        instance_id=instance_id,
    )

    baseline_summary = _build_baseline_summary(
        baseline_measurements
    )

    # ---------------------------------------------------------
    # 4. Create and start the experiment record
    # ---------------------------------------------------------

    experiment_id = create_experiment(
        recommendation_id=recommendation_id,
        query_id=query_id,
        experiment_type=selected_record["recommendation_type"],
        instance_id=instance_id,
    )

    mark_experiment_running(experiment_id)

    # ---------------------------------------------------------
    # 5. Execute the selected recommendation
    # ---------------------------------------------------------

    recommendation = recommendation_to_execute

    try:
        execution_result = execute_recommendation(
            recommendation=recommendation,
            original_query=original_query,
            baseline_measurements=baseline_measurements,
            repetitions=repetitions,
        )

        execution_status = execution_result["status"]
        decision = execution_result["decision"]

        # -----------------------------------------------------
        # 5A. Handle recommendations that were not completed
        # -----------------------------------------------------

        if execution_status != "completed":
            database_status = (
                "not_executable"
                if execution_status == "not_executable"
                else "failed"
            )

            experiment_details = execution_result.get(
                "experiment",
                {},
            )

            finalize_experiment(
                experiment_id=experiment_id,
                execution_status=database_status,
                decision=decision,
                rollback_performed=execution_result.get(
                    "rollback_performed",
                    False,
                ),
                baseline_summary=baseline_summary,
                validation_summary={
                    "execution_result": execution_result,
                },
                error_message=execution_result.get("error")
                or experiment_details.get("error"),
                index_creation_time_ms=experiment_details.get(
                    "index_creation_time_ms"
                ),
            )

            result.update(
                {
                    "status": database_status,
                    "experiment": {
                        "experiment_id": experiment_id,
                        "recommendation_id": recommendation_id,
                        "execution_result": execution_result,
                    },
                }
            )

            return result

        # -----------------------------------------------------
        # 6. Persist optimized plans and measurements
        # -----------------------------------------------------

        experiment = execution_result["experiment"]

        evidence_summary = persist_optimized_evidence(
            query_id=query_id,
            instance_id=instance_id,
            experiment_id=experiment_id,
            measurements=experiment["measurements"],
        )

        optimized_summary = {
            "measurement_count": evidence_summary[
                "measurement_count"
            ],
            "median_planning_time_ms": evidence_summary[
                "median_planning_time_ms"
            ],
            "median_execution_time_ms": evidence_summary[
                "median_execution_time_ms"
            ],
            "plan_id": evidence_summary["plan_id"],
        }

        # -----------------------------------------------------
        # 7. Build and persist validation results
        # -----------------------------------------------------

        validation_result = _build_index_validation_result(
            recommendation=recommendation,
            experiment=experiment,
            performance_check=execution_result[
                "performance_validation"
            ],
            experiment_id=experiment_id,
        )

        validation_id = persist_validation_result(
            recommendation_id=recommendation_id,
            result=validation_result,
        )

        final_decision = _decision_from_validation_status(
            validation_result["overall_status"]
        )

        validation_summary = {
            "validation_id": validation_id,
            "overall_status": validation_result["overall_status"],
            "regression_detected": validation_result[
                "regression_detected"
            ],
        }

        # -----------------------------------------------------
        # 8. Finalize the experiment record
        # -----------------------------------------------------

        finalize_experiment(
            experiment_id=experiment_id,
            execution_status="completed",
            decision=final_decision,
            rollback_performed=experiment["rollback_performed"],
            baseline_summary=baseline_summary,
            optimized_summary=optimized_summary,
            validation_summary=validation_summary,
            index_creation_time_ms=experiment.get(
                "index_creation_time_ms"
            ),
        )

        result.update(
            {
                "status": "completed",
                "experiment": {
                    "experiment_id": experiment_id,
                    "recommendation_id": recommendation_id,
                    "query_id": query_id,
                    "instance_id": instance_id,
                    "decision": final_decision,
                    "execution_result": execution_result,
                    "evidence_summary": evidence_summary,
                    "validation_id": validation_id,
                    "validation_result": validation_result,
                },
            }
        )

        return result

    except Exception as exc:
        # If an error occurs after the experiment starts, try to
        # record the failure rather than leaving it marked running.
        try:
            finalize_experiment(
                experiment_id=experiment_id,
                execution_status="failed",
                decision="inconclusive",
                rollback_performed=False,
                baseline_summary=baseline_summary,
                error_message=str(exc),
            )
        except Exception:
            pass

        raise
