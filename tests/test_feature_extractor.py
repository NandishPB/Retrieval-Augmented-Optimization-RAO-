
from pprint import pprint

from src.analysis.feature_extractor import extract_features


query = """
SELECT t.production_year, COUNT(*) AS movie_count
FROM title AS t
JOIN movie_companies AS mc
    ON t.id = mc.movie_id
WHERE t.production_year > 2000
  AND mc.company_id = 123
GROUP BY t.production_year
ORDER BY movie_count DESC
LIMIT 10;
"""


features = extract_features(query)

print("Extracted Query Features:")
pprint(features)
