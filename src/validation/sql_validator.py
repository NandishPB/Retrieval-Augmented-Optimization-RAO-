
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


def validate_sql(sql: str | None) -> ValidationCheck:
    """
    Validate a proposed SQL statement without executing it.

    SELECT:
        Parse with SQLGlot and ask PostgreSQL to plan it using EXPLAIN.

    CREATE INDEX:
        Perform SQLGlot syntax validation only.
        Never execute index creation automatically.
    """

    if not sql or not sql.strip():
        return _result(
            "not_applicable",
            "No executable SQL statement was provided.",
            {"reason": "missing_sql"},
        )

    # Step 1: Parse using PostgreSQL dialect.
    try:
        parsed_statements = sqlglot.parse(
            sql,
            read="postgres",
        )

        parsed_statements = [
            statement
            for statement in parsed_statements
            if statement is not None
        ]

    except ParseError as exc:
        return _result(
            "failed",
            "SQL syntax parsing failed.",
            {
                "stage": "sqlglot_parsing",
                "error": str(exc),
            },
        )

    if len(parsed_statements) != 1:
        return _result(
            "failed",
            "Exactly one SQL statement is required.",
            {
                "statement_count": len(parsed_statements),
            },
        )

    statement = parsed_statements[0]
    statement_type = statement.key.upper()

    # Step 2: Handle SELECT statements.
    if statement_type == "SELECT":
        try:
            with get_connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        f"EXPLAIN (FORMAT JSON) {sql}"
                    )
                    plan = cursor.fetchone()[0]

            return _result(
                "passed",
                "SQL parsed and PostgreSQL successfully generated an execution plan.",
                {
                    "statement_type": statement_type,
                    "sqlglot_parsing": "passed",
                    "postgres_explain": "passed",
                    "execution_performed": False,
                    "plan_available": plan is not None,
                },
            )

        except Exception as exc:
            return _result(
                "failed",
                "PostgreSQL could not generate an execution plan.",
                {
                    "statement_type": statement_type,
                    "sqlglot_parsing": "passed",
                    "postgres_explain": "failed",
                    "execution_performed": False,
                    "error": str(exc),
                },
            )

    # Step 3: Handle CREATE INDEX without executing it.
    if statement_type == "CREATE":
        is_index_statement = (
            statement.args.get("kind") == "INDEX"
        )

        if is_index_statement:
            return _result(
                "passed",
                "CREATE INDEX passed SQLGlot syntax parsing. PostgreSQL execution was not attempted.",
                {
                    "statement_type": "CREATE INDEX",
                    "sqlglot_parsing": "passed",
                    "postgres_execution": "not_performed",
                    "index_created": False,
                },
            )

    # Step 4: Reject unsupported statement types.
    return _result(
        "not_applicable",
        "This SQL statement type is not supported by the initial validator.",
        {
            "statement_type": statement_type,
            "supported_types": [
                "SELECT",
                "CREATE INDEX",
            ],
        },
    )
