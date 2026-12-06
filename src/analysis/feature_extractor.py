
from sqlglot import exp

from src.analysis.sql_parser import (
    parse_sql,
    get_query_type,
    get_tables
)


def is_join_predicate(predicate):
    """
    Identify equality conditions connecting columns
    from different tables.
    """

    if not isinstance(predicate, exp.EQ):
        return False

    left = predicate.this
    right = predicate.expression

    if not isinstance(left, exp.Column):
        return False

    if not isinstance(right, exp.Column):
        return False

    # Qualified columns provide table aliases or names.
    return bool(left.table and right.table and left.table != right.table)


def extract_features(query: str) -> dict:
    """
    Extract structural features from a SQL query.
    """

    expression = parse_sql(query)

    tables = get_tables(expression)

    joins = list(expression.find_all(exp.Join))

    where_clause = expression.find(exp.Where)

    where_predicates = (
        list(where_clause.this.find_all(exp.Predicate))
        if where_clause
        else []
    )

    join_predicates = [
        predicate
        for predicate in where_predicates
        if is_join_predicate(predicate)
    ]

    explicit_join_conditions = [
        join.args.get("on")
        for join in joins
        if join.args.get("on") is not None
    ]

    explicit_join_predicate_count = sum(
        len(list(condition.find_all(exp.Predicate)))
        for condition in explicit_join_conditions
    )

    join_condition_count = (
        len(join_predicates) + explicit_join_predicate_count
    )

    subqueries = list(expression.find_all(exp.Subquery))

    aggregations = list(expression.find_all(exp.AggFunc))

    group_by = expression.find(exp.Group)
    order_by = expression.find(exp.Order)
    limit = expression.find(exp.Limit)

    features = {
        "query_type": get_query_type(expression),
        "tables": tables,
        "table_count": len(tables),
        "join_count": len(joins),

        "predicate_count": len(where_predicates),
        "filter_predicate_count": (
            len(where_predicates) - len(join_predicates)
        ),
        "join_condition_count": join_condition_count,

        "subquery_count": len(subqueries),
        "aggregation_count": len(aggregations),
        "has_group_by": group_by is not None,
        "has_order_by": order_by is not None,
        "has_limit": limit is not None
    }

    return features
