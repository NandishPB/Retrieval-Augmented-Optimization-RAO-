
from src.analysis.query_normalizer import (
    normalize_query,
    generate_query_fingerprint
)


query_1 = """
SELECT * FROM title
WHERE production_year = 2000;
"""

query_2 = """
SELECT * FROM title
WHERE production_year = 2010;
"""


normalized_1 = normalize_query(query_1)
normalized_2 = normalize_query(query_2)

fingerprint_1 = generate_query_fingerprint(query_1)
fingerprint_2 = generate_query_fingerprint(query_2)


print("Normalized Query 1:", normalized_1)
print("Normalized Query 2:", normalized_2)

print("\nFingerprint 1:", fingerprint_1)
print("Fingerprint 2:", fingerprint_2)

print("\nSame normalized structure:",
      normalized_1 == normalized_2)

print("Same fingerprint:",
      fingerprint_1 == fingerprint_2)
