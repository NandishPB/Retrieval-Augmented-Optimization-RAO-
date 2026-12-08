import re
from typing import Any

from src.agents.contracts import Recommendation
from src.validation.sql_validator import validate_sql


def assess_execution_eligibility(
    recommendation: Recommendation,
) -> dict[str, Any]:
    """
    Check whether a recommendation can enter the controlled
    optimization-execution workflow.

    This function performs preflight checks only.
    It does not execute SQL or modify the database.
    """

    recommendation_type = recommendation.get("recommendation_type")
    proposed_change = recommendation.get("proposed_change", {})

    # -----------------------------------------------------
    # Check 1: Is this recommendation type supported?
    # -----------------------------------------------------

    if recommendation_type != "index_creation":
        return {
            "status": "not_executable",
            "eligible": False,
            "recommendation_type": recommendation_type,
            "reason": (
                "This recommendation type is not yet supported "
                "by the execution engine."
            ),
        }

    # -----------------------------------------------------
    # Check 2: Is a candidate SQL statement available?
    # -----------------------------------------------------

    candidate_sql = proposed_change.get("sql")

    if not isinstance(candidate_sql, str) or not candidate_sql.strip():
        return {
            "status": "not_executable",
            "eligible": False,
            "recommendation_type": recommendation_type,
            "reason": "No valid candidate SQL was provided.",
        }

    # -----------------------------------------------------
    # Check 3: Reject CREATE INDEX CONCURRENTLY
    # -----------------------------------------------------
    # Our initial index experiments will use transactional
    # CREATE INDEX followed by ROLLBACK.
    # PostgreSQL does not allow CREATE INDEX CONCURRENTLY
    # inside a transaction block.

    if re.search(r"\bCONCURRENTLY\b", candidate_sql, re.IGNORECASE):
        return {
            "status": "not_executable",
            "eligible": False,
            "recommendation_type": recommendation_type,
            "reason": (
                "CREATE INDEX CONCURRENTLY is not supported "
                "in the transactional experiment workflow."
            ),
        }

    # -----------------------------------------------------
    # Check 4: Validate candidate SQL syntax
    # -----------------------------------------------------

    sql_validation = validate_sql(candidate_sql)

    if sql_validation["status"] != "passed":
        return {
            "status": "not_executable",
            "eligible": False,
            "recommendation_type": recommendation_type,
            "candidate_sql": candidate_sql,
            "sql_validation": sql_validation,
            "reason": "Candidate SQL did not pass syntax validation.",
        }

    # -----------------------------------------------------
    # All preflight checks passed
    # -----------------------------------------------------

    return {
        "status": "eligible",
        "eligible": True,
        "recommendation_type": recommendation_type,
        "candidate_sql": candidate_sql,
        "sql_validation": sql_validation,
        "execution_scope": "transactional",
        "reason": (
            "Recommendation passed preflight checks and is eligible "
            "for a controlled transactional experiment."
        ),
    }