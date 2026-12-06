
from pathlib import Path
from pprint import pprint

from src.analysis.query_analyzer import analyze_query


PROJECT_ROOT = Path(__file__).resolve().parents[1]

query_file = (
    PROJECT_ROOT
    / "datasets"
    / "job"
    / "queries"
    / "job"
    / "1a.sql"
)

query = query_file.read_text(encoding="utf-8")

print("Testing JOB query:", query_file.name)

result = analyze_query(query)

print("\nJOB Query Analysis Result:")
pprint(result)
