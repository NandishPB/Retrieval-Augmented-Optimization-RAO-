
from pprint import pprint

from src.analysis.query_analyzer import analyze_query


query = """
SELECT title, production_year
FROM title
WHERE production_year > 2000;
"""


result = analyze_query(query)

print("Complete RAO Query Analysis:")
pprint(result)
