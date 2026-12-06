
from pprint import pprint

from src.analysis.plan_analyzer import (
    get_query_plan,
    extract_plan_features
)


query = """
SELECT title, production_year
FROM title
WHERE production_year > 2000;
"""


plan = get_query_plan(query)

features = extract_plan_features(plan)

print("PostgreSQL Estimated Execution Plan:")
pprint(plan)

print("\nExtracted Plan Features:")
pprint(features)
