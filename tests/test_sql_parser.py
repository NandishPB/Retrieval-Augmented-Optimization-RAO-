
from src.analysis.sql_parser import (
    parse_sql,
    get_query_type,
    get_tables
)


query = """
SELECT t.title, mc.note
FROM title AS t
JOIN movie_companies AS mc
    ON t.id = mc.movie_id
WHERE t.production_year > 2000;
"""


expression = parse_sql(query)

print("SQL parsing successful!")
print("Query type:", get_query_type(expression))
print("Tables:", get_tables(expression))
print("\nParsed SQL:")
print(expression.sql(dialect="postgres"))
