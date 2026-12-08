
from pathlib import Path

from src.analysis.query_analyzer import analyze_query
from src.agents.sql_rewrite_agent import run_sql_rewrite_agent


def build_context(query):
    analysis = analyze_query(query)

    return {
        "raw_query": query,
        "normalized_query": analysis["normalized_query"],
        "query_fingerprint": analysis["fingerprint"],
        "query_type": analysis["query_type"],
        "structural_features": analysis["structural_features"],
        "plan_features": analysis["plan_features"],
        "plan_tree": analysis["plan_features"]["plan_tree"],
    }


# Test 1: Real JOB query
job_query = Path(
    "datasets/job/queries/job/10a.sql"
).read_text(encoding="utf-8")

job_result = run_sql_rewrite_agent(build_context(job_query))

print("\n========== JOB QUERY TEST ==========")
print("Status:", job_result["status"])
print("Summary:", job_result["analysis_summary"])

for finding in job_result["findings"]:
    print("-", finding["finding_type"], ":", finding["description"])


# Test 2: Controlled query
test_query = """
SELECT *
FROM title
WHERE production_year = 1995
  AND production_year = 1995;
"""

test_result = run_sql_rewrite_agent(build_context(test_query))

print("\n========== CONTROLLED QUERY TEST ==========")
print("Status:", test_result["status"])
print("Summary:", test_result["analysis_summary"])

for finding in test_result["findings"]:
    print("-", finding["finding_type"], ":", finding["description"])

print("\nEvidence items:", len(test_result["evidence"]))
print("Recommendations:", len(test_result["recommendations"]))
print("Requires validation:", test_result["requires_validation"])
