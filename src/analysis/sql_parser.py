
import sqlglot
from sqlglot import exp


def parse_sql(query: str):
    """
    Parse a SQL query using the PostgreSQL dialect.

    Returns the parsed SQL expression.
    """

    if not query or not query.strip():
        raise ValueError("SQL query cannot be empty.")

    statements = sqlglot.parse(query, read="postgres")

    if len(statements) != 1:
        raise ValueError("Expected exactly one SQL statement.")

    expression = statements[0]

    if expression is None:
        raise ValueError("Unable to parse SQL query.")

    return expression


def get_query_type(expression):
    """Identify the SQL statement type."""

    return expression.key.upper()


def get_tables(expression):
    """Extract table names from the SQL query."""

    return sorted({
        table.name
        for table in expression.find_all(exp.Table)
    })
