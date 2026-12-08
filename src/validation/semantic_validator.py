
import json
from collections import Counter
from typing import Any

import sqlglot
from sqlglot.errors import ParseError

from src.database.connection import get_connection
from src.validation.contracts import ValidationCheck


MAX_ROWS = 10_000
STATEMENT_TIMEOUT = "30s"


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


def _parse_select(sql: str):
    """Parse exactly one SELECT statement."""

    try:
        statements = [
            statement
            for statement in sqlglot.parse(sql, read="postgres")
            if statement is not None
        ]
    except ParseError as exc:
        raise ValueError(f"SQL parsing failed: {exc}") from exc

    if len(statements) != 1:
        raise ValueError("Exactly one SQL statement is required.")

    statement = statements[0]

    if statement.key.upper() != "SELECT":
        raise ValueError("Only SELECT statements are supported.")

    return statement


def _canonical_row(row: tuple[Any, ...]) -> str:
    """Convert a database row into a comparable representation."""

    return json.dumps(
        row,
        sort_keys=True,
        default=str,
        separators=(",", ":"),
    )


def _compare_results(
    original_rows: list[tuple[Any, ...]],
    proposed_rows: list[tuple[Any, ...]],
    ordered: bool,
) -> bool:

    original = [_canonical_row(row) for row in original_rows]
    proposed = [_canonical_row(row) for row in proposed_rows]

    if ordered:
        return original == proposed

    return Counter(original) == Counter(proposed)


def validate_semantic_equivalence(
    original_sql: str | None,
    proposed_sql: str | None,
) -> ValidationCheck:
    """
    Compare original and proposed SELECT query results.

    Both queries execute in the same read-only transaction and
    therefore use the same transaction snapshot.
    """

    if not original_sql or not proposed_sql:
        return _result(
            "not_applicable",
            "Both original and proposed SQL statements are required.",
            {"reason": "missing_sql"},
        )

    try:
        original_ast = _parse_select(original_sql)
        _parse_select(proposed_sql)

    except ValueError as exc:
        return _result(
            "failed",
            "SQL validation failed before semantic comparison.",
            {"error": str(exc)},
        )

    ordered = original_ast.args.get("order") is not None

    try:
        with get_connection() as connection:
            with connection.transaction():
                with connection.cursor() as cursor:

                    cursor.execute(
                        "SET TRANSACTION ISOLATION LEVEL "
                        "REPEATABLE READ, READ ONLY"
                    )

                    cursor.execute(
                        f"SET LOCAL statement_timeout = '{STATEMENT_TIMEOUT}'"
                    )

                    results = []

                    for sql in (original_sql, proposed_sql):
                        cursor.execute(sql)

                        columns = [
                            description.name
                            for description in cursor.description
                        ]

                        rows = cursor.fetchmany(MAX_ROWS + 1)

                        if len(rows) > MAX_ROWS:
                            return _result(
                                "inconclusive",
                                "Result exceeded the semantic comparison row limit.",
                                {
                                    "maximum_rows": MAX_ROWS,
                                    "execution_performed": True,
                                },
                            )

                        results.append((columns, rows))

                    original_columns, original_rows = results[0]
                    proposed_columns, proposed_rows = results[1]

                    if original_columns != proposed_columns:
                        return _result(
                            "failed",
                            "Original and proposed queries return different columns.",
                            {
                                "original_columns": original_columns,
                                "proposed_columns": proposed_columns,
                                "execution_performed": True,
                            },
                        )

                    equivalent = _compare_results(
                        original_rows,
                        proposed_rows,
                        ordered,
                    )

                    return _result(
                        "passed" if equivalent else "failed",
                        (
                            "Query results are equivalent."
                            if equivalent
                            else "Query results differ."
                        ),
                        {
                            "original_row_count": len(original_rows),
                            "proposed_row_count": len(proposed_rows),
                            "comparison_mode": (
                                "ordered" if ordered else "multiset"
                            ),
                            "execution_performed": True,
                            "equivalent": equivalent,
                        },
                    )

    except Exception as exc:
        return _result(
            "inconclusive",
            "Semantic comparison could not be completed.",
            {
                "error": str(exc),
                "execution_performed": True,
            },
        )
