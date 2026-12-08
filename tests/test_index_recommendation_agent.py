
from pathlib import Path

from src.analysis.query_analyzer import analyze_query
from src.agents.index_recommendation_agent import (
    run_index_recommendation_agent,
)


query_path = Path("datasets/job/queries/job/10a.sql")
query = query_path.read_text(encoding="utf-8")

analysis = analyze_query(query)

context = {
    "raw_query": query,
    "normalized_query": analysis["normalized_query"],
    "query_fingerprint": analysis["fingerprint"],
    "query_type": analysis["query_type"],
    "structural_features": analysis["structural_features"],
    "plan_features": analysis["plan_features"],
    "plan_tree": analysis["plan_features"]["plan_tree"],
}

result = run_index_recommendation_agent(context)

print("\n========== INDEX RECOMMENDATION AGENT RESULT ==========")
print("Status:", result["status"])
print("Summary:", result["analysis_summary"])

print("\nFindings:")
for finding in result["findings"]:
    print("-", finding["description"])

print("\nRecommendations:")
for recommendation in result["recommendations"]:
    print("-", recommendation["description"])
    print("  Suggested SQL:", recommendation["proposed_change"].get("sql"))

print("\nEvidence items:", len(result["evidence"]))
print("Requires validation:", result["requires_validation"])
