
import hashlib
import sqlglot
from sqlglot import exp

from src.analysis.sql_parser import parse_sql


def normalize_query(query: str) -> str:
    """
    Normalize SQL by replacing literal values
    with type-specific placeholders.
    """

    expression = parse_sql(query)

    def replace_literals(node):
        if isinstance(node, exp.Literal):
            if node.is_string:
                return exp.Literal.string("__STRING__")

            return exp.Literal.number(0)

        return node

    normalized_expression = expression.transform(replace_literals)

    return normalized_expression.sql(
        dialect="postgres",
        normalize=True,
        comments=False
    )


def generate_query_fingerprint(query: str) -> str:
    """Generate SHA-256 fingerprint of normalized SQL."""

    normalized = normalize_query(query)

    return hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()
