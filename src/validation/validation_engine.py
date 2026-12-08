
from typing import Any

from psycopg.types.json import Jsonb

from src.database.connection import get_connection
from src.validation.applicability import get_validation_applicability
from src.validation.contracts import (
    ValidationCheck,
    ValidationResult,
)
from src.validation.sql_validator import validate_sql
from src.validation.semantic_validator import (
    validate_semantic_equivalence,
)
from src.validation.plan_validator import validate_execution_plan
from src.validation.performance_validator import validate_performance


def make_check(
    status: str,
    summary: str,
    details: dict[str, Any] | None = None,
) -> ValidationCheck:
    return {
        "status": status,
        "summary": summary,
        "details": details or {},
    }


def not_applicable_check(reason: str) -> ValidationCheck:
    return make_check(
        "not_applicable",
        reason,
    )


def inconclusive_check(reason: str) -> ValidationCheck:
    return make_check(
        "inconclusive",
        reason,
        {"reason": "validation_environment_unavailable"},
    )


def _get_candidate_sql(
    recommendation_type: str,
    proposed_change: dict[str, Any],
) -> str | None:

    if recommendation_type == "index_creation":
        return proposed_change.get("sql")

    if recommendation_type == "sql_rewrite":
        return (
            proposed_change.get("rewritten_sql")
            or proposed_change.get("optimized_sql")
        )

    return None


def _determine_overall_status(
    checks: dict[str, ValidationCheck],
    applicability: dict[str, bool],
    has_candidate_change: bool,
) -> str:

    if not has_candidate_change:
        return "not_executable"

    applicable_checks = [
        checks[name]
        for name, is_applicable in applicability.items()
        if is_applicable
    ]

    if not applicable_checks:
        return "not_executable"

    if any(
        check["status"] == "failed"
        for check in applicable_checks
    ):
        return "rejected"

    if all(
        check["status"] == "passed"
        for check in applicable_checks
    ):
        return "validated"

    return "inconclusive"


def validate_recommendation(
    recommendation: dict[str, Any],
    original_sql: str,
    baseline_measurements: list[dict[str, Any]] | None = None,
    optimized_measurements: list[dict[str, Any]] | None = None,
) -> ValidationResult:
    """
    Coordinate validation of a specialist-agent recommendation.

    This function does not apply optimization changes or write
    anything to the knowledge base.
    """

    recommendation_type = recommendation["recommendation_type"]
    proposed_change = recommendation.get("proposed_change", {})

    applicability = get_validation_applicability(
        recommendation_type
    )

    candidate_sql = _get_candidate_sql(
        recommendation_type,
        proposed_change,
    )

    # -----------------------------------------------------
    # Determine whether a concrete executable change exists.
    # -----------------------------------------------------

    has_candidate_change = False

    if recommendation_type in ("index_creation", "sql_rewrite"):
        has_candidate_change = bool(candidate_sql)

    elif recommendation_type == "join_order_hint":
        has_candidate_change = bool(
            proposed_change.get("hint_text")
        )

    # Join-order hints cannot currently be applied because
    # pg_hint_plan is unavailable.
    # Investigation recommendations are not executable.

    # -----------------------------------------------------
    # SQL validation
    # -----------------------------------------------------

    if not applicability["sql"]:
        sql_check = not_applicable_check(
            "SQL validation is not applicable to this recommendation."
        )

    elif recommendation_type == "index_creation":
        if candidate_sql:
            sql_check = validate_sql(candidate_sql)
        else:
            sql_check = not_applicable_check(
                "No index creation SQL was provided."
            )

    elif recommendation_type == "sql_rewrite":
        if candidate_sql:
            sql_check = validate_sql(candidate_sql)
        else:
            sql_check = not_applicable_check(
                "The agent has not generated rewritten SQL."
            )

    else:
        sql_check = inconclusive_check(
            "The proposed change cannot currently be applied for SQL validation."
        )

    # -----------------------------------------------------
    # Semantic validation
    # -----------------------------------------------------

    if not applicability["semantic"]:
        semantic_check = not_applicable_check(
            "Semantic equivalence is not directly applicable to this recommendation."
        )

    elif recommendation_type == "sql_rewrite" and candidate_sql:
        semantic_check = validate_semantic_equivalence(
            original_sql,
            candidate_sql,
        )

    else:
        semantic_check = inconclusive_check(
            "A concrete optimized query is not available for comparison."
        )

    # -----------------------------------------------------
    # Plan validation
    # -----------------------------------------------------

    if not applicability["plan"]:
        plan_check = not_applicable_check(
            "Plan validation is not applicable to this recommendation."
        )

    elif recommendation_type == "sql_rewrite" and candidate_sql:
        plan_check = validate_execution_plan(candidate_sql)

    else:
        plan_check = inconclusive_check(
            "The proposed optimization cannot currently be applied to generate its execution plan."
        )

    # -----------------------------------------------------
    # Performance validation
    # -----------------------------------------------------

    if not applicability["performance"]:
        performance_check = not_applicable_check(
            "Performance validation is not applicable to this recommendation."
        )

    elif (
        recommendation_type == "sql_rewrite"
        and candidate_sql
        and baseline_measurements is not None
        and optimized_measurements is not None
    ):
        performance_check = validate_performance(
            baseline_measurements,
            optimized_measurements,
        )

    else:
        performance_check = inconclusive_check(
            "Comparable baseline and optimized measurements from an applied optimization are not available."
        )

    # -----------------------------------------------------
    # Determine final validation status.
    # -----------------------------------------------------

    checks = [
        sql_check,
        semantic_check,
        plan_check,
        performance_check,
    ]

    overall_status = _determine_overall_status(
    {
        "sql": sql_check,
        "semantic": semantic_check,
        "plan": plan_check,
        "performance": performance_check,
    },
    applicability,
    has_candidate_change,
    )

    if overall_status == "validated":
        summary = "All required validation checks passed."

    elif overall_status == "rejected":
        summary = "At least one validation check failed."

    elif overall_status == "not_executable":
        summary = "The recommendation does not contain an executable optimization."

    else:
        summary = "The recommendation requires further validation."

    regression_detected = None

    if "regression_detected" in performance_check["details"]:
        regression_detected = performance_check["details"][
            "regression_detected"
        ]

    return {
        "sql_validation": sql_check,
        "semantic_validation": semantic_check,
        "plan_validation": plan_check,
        "performance_validation": performance_check,
        "overall_status": overall_status,
        "regression_detected": regression_detected,
        "validation_summary": summary,
        "validation_details": {
            "recommendation_type": recommendation_type,
            "applicability": applicability,
            "proposed_change": proposed_change,
        },
    }


def persist_validation_result(
    recommendation_id: int,
    result: ValidationResult,
    experiment_id: int | None = None,
) -> int:
    """
    Store a validation result for an existing recommendation.

    Optionally associates the validation result with an
    optimization experiment through validation_details.

    Returns the generated validation_id.
    """

    def database_value(check: ValidationCheck) -> bool | None:
        if check["status"] == "passed":
            return True

        if check["status"] == "failed":
            return False

        return None

    validation_details = {
        "sql_validation": result["sql_validation"],
        "semantic_validation": result["semantic_validation"],
        "plan_validation": result["plan_validation"],
        "performance_validation": result["performance_validation"],
        "overall_status": result["overall_status"],
        "validation_summary": result["validation_summary"],
        "additional_details": {
            **result["validation_details"],
            "experiment_id": experiment_id,
        },
    }

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO rao.validation_results (
                    recommendation_id,
                    sql_valid,
                    semantic_equivalence,
                    plan_valid,
                    regression_detected,
                    validation_details
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING validation_id
                """,
                (
                    recommendation_id,
                    database_value(result["sql_validation"]),
                    database_value(result["semantic_validation"]),
                    database_value(result["plan_validation"]),
                    result["regression_detected"],
                    Jsonb(validation_details),
                ),
            )

            validation_id = cursor.fetchone()[0]

    return validation_id
