
from typing import Any

import sqlglot
from sqlglot.errors import ParseError

from src.database.connection import get_connection
from src.validation.contracts import ValidationCheck


def _result(
    status: str,
    summary: str,
    details: dict[str, Any],
) -> ValidationCheck:
    return {
        "status": status,
        "summary": summary,
        "details": details,
    }


def _count_plan_nodes(node: dict[str, Any]) -> int:
    """Count nodes recursively in a PostgreSQL plan tree."""

    count = 1

    for child in node.get("Plans", []):
        count += _count_plan_nodes(child)

    return count


def validate_execution_plan(
    sql: str | None,
) -> ValidationCheck:
    """
    Validate whether PostgreSQL can generate a structurally valid
    estimated execution plan for a SELECT statement.

    EXPLAIN is used without ANALYZE, so the query is not executed.
    """

    if not sql or not sql.strip():
        return _result(
            "not_applicable",
            "No SQL statement was provided for plan validation.",
            {"reason": "missing_sql"},
        )

    # Step 1: Parse and enforce a single SELECT statement.
    try:
        statements = [
            statement
            for statement in sqlglot.parse(sql, read="postgres")
            if statement is not None
        ]

        if len(statements) != 1:
            return _result(
                "failed",
                "Exactly one SQL statement is required.",
                {"statement_count": len(statements)},
            )

        if statements[0].key.upper() != "SELECT":
            return _result(
                "not_applicable",
                "Plan validation currently supports SELECT statements only.",
                {"statement_type": statements[0].key.upper()},
            )

    except ParseError as exc:
        return _result(
            "failed",
            "SQL parsing failed before plan validation.",
            {
                "stage": "sqlglot_parsing",
                "error": str(exc),
            },
        )

    # Step 2: Request an estimated PostgreSQL execution plan.
    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"EXPLAIN (FORMAT JSON) {sql}"
                )
                result = cursor.fetchone()

        if not result or not result[0]:
            return _result(
                "failed",
                "PostgreSQL returned an empty execution plan.",
                {"postgres_explain": "empty_result"},
            )

        explain_result = result[0]

        # PostgreSQL JSON EXPLAIN normally returns a list
        # containing one dictionary with a Plan key.
        if isinstance(explain_result, str):
            import json
            explain_result = json.loads(explain_result)

        if (
            not isinstance(explain_result, list)
            or not explain_result
            or not isinstance(explain_result[0], dict)
        ):
            return _result(
                "failed",
                "PostgreSQL returned an unexpected EXPLAIN structure.",
                {"returned_type": type(explain_result).__name__},
            )

        root_plan = explain_result[0].get("Plan")

        if not isinstance(root_plan, dict):
            return _result(
                "failed",
                "The execution plan does not contain a valid root Plan node.",
                {"plan_available": False},
            )

        if not isinstance(root_plan.get("Node Type"), str):
            return _result(
                "failed",
                "The root plan node is missing its Node Type.",
                {"root_plan": root_plan},
            )

        node_count = _count_plan_nodes(root_plan)

        return _result(
            "passed",
            "PostgreSQL generated a structurally valid estimated execution plan.",
            {
                "postgres_explain": "passed",
                "execution_performed": False,
                "root_node_type": root_plan["Node Type"],
                "total_cost": root_plan.get("Total Cost"),
                "estimated_rows": root_plan.get("Plan Rows"),
                "plan_node_count": node_count,
            },
        )

    except Exception as exc:
        return _result(
            "failed",
            "PostgreSQL could not generate or validate the execution plan.",
            {
                "postgres_explain": "failed",
                "execution_performed": False,
                "error": str(exc),
            },
        )
