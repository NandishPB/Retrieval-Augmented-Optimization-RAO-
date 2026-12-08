
from sqlglot import exp, parse_one

from src.database.connection import get_connection


def extract_candidate_columns(query):
    expression = parse_one(query, read="postgres")

    candidates = {}

    for column in expression.find_all(exp.Column):
        table_alias = column.table
        column_name = column.name

        if not table_alias or not column_name:
            continue

        # Only consider columns used in WHERE and JOIN conditions.
        parent = column.parent

        while parent is not None:
            if isinstance(parent, (exp.Where, exp.Join)):
                break
            parent = parent.parent

        if parent is None:
            continue

        key = (table_alias, column_name)
        candidates.setdefault(key, set()).add(
            "filter" if isinstance(parent, exp.Where) else "join"
        )

    return [
        {
            "table_alias": table,
            "column_name": column,
            "usage": sorted(usage),
        }
        for (table, column), usage in sorted(candidates.items())
    ]


def get_table_metadata(query):
    expression = parse_one(query, read="postgres")

    tables = {}

    for table in expression.find_all(exp.Table):
        alias = table.alias_or_name
        table_name = table.name
        schema_name = table.db or "public"

        tables[alias] = {
            "table_name": table_name,
            "schema_name": schema_name,
        }

    return tables



def get_existing_indexes(table_metadata):
    connection = get_connection()

    try:
        cursor = connection.cursor()
        indexes = {}

        for alias, details in table_metadata.items():
            cursor.execute(
                """
                SELECT
                    index_class.relname AS index_name,
                    access_method.amname AS access_method,
                    attribute.attname AS leading_column,
                    index_data.indpred IS NOT NULL AS is_partial,
                    index_data.indisvalid,
                    index_data.indisready
                FROM pg_index AS index_data
                JOIN pg_class AS table_class
                    ON table_class.oid = index_data.indrelid
                JOIN pg_namespace AS namespace
                    ON namespace.oid = table_class.relnamespace
                JOIN pg_class AS index_class
                    ON index_class.oid = index_data.indexrelid
                JOIN pg_am AS access_method
                    ON access_method.oid = index_class.relam
                CROSS JOIN LATERAL
                    unnest(index_data.indkey)
                    WITH ORDINALITY AS key_column(attnum, position)
                LEFT JOIN pg_attribute AS attribute
                    ON attribute.attrelid = table_class.oid
                   AND attribute.attnum = key_column.attnum
                WHERE namespace.nspname = %s
                  AND table_class.relname = %s
                  AND key_column.position = 1
                  AND key_column.position <= index_data.indnkeyatts
                ORDER BY index_class.relname;
                """,
                (
                    details["schema_name"],
                    details["table_name"],
                ),
            )

            indexes[alias] = [
                {
                    "index_name": row[0],
                    "access_method": row[1],
                    "leading_column": row[2],
                    "is_partial": row[3],
                    "is_valid": row[4],
                    "is_ready": row[5],
                }
                for row in cursor.fetchall()
            ]

        return indexes

    finally:
        connection.close()



def analyze_index_opportunities(query):
    candidates = extract_candidate_columns(query)
    tables = get_table_metadata(query)
    existing_indexes = get_existing_indexes(tables)

    recommendations = []

    for candidate in candidates:
        alias = candidate["table_alias"]

        if alias not in tables:
            continue

        column_name = candidate["column_name"]

        # Check whether an existing index definition includes
        # this candidate column.
        indexed = False

        for index in existing_indexes.get(alias, []):
            if (
                index["leading_column"] == column_name
                and not index["is_partial"]
                and index["is_valid"]
                and index["is_ready"]
            ):
                indexed = True
                break

        if indexed:
            continue

        table_name = tables[alias]["table_name"]
        schema_name = tables[alias]["schema_name"]

        recommendations.append({
            "table_alias": alias,
            "table_name": table_name,
            "schema_name": schema_name,
            "column_name": column_name,
            "usage": candidate["usage"],
            "suggested_index": (
                f"CREATE INDEX ON "
                f'"{schema_name}"."{table_name}" '
                f'("{column_name}");'
            ),
        })

    return {
        "status": "success" if recommendations else "no_op",
        "candidate_columns": candidates,
        "existing_indexes": existing_indexes,
        "recommendations": recommendations,
        "analysis_method": "sql_predicate_and_catalog_comparison",
        "limitations": [
            "Index recommendations are based on SQL structure.",
            "Existing index detection is a preliminary column-name check.",
            "Composite index ordering is not optimized.",
            "Index selectivity and table size are not yet considered.",
            "Every recommendation requires plan and performance validation.",
        ],
    }
