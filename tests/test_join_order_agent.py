from pathlib import Path

from src.analysis.query_analyzer import analyze_query
from src.agents.join_order_agent import run_join_order_agent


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

result = run_join_order_agent(context)

print("\n========== JOIN ORDER AGENT RESULT ==========")
print("Status:", result["status"])
print("Summary:", result["analysis_summary"])
print("\nFindings:")
for finding in result["findings"]:
    print("-", finding["description"])

print("\nRecommendations:")
for recommendation in result["recommendations"]:
    print("-", recommendation["description"])
    print("  Candidate hint:", recommendation["proposed_change"].get("hint_text"))

print("\nEvidence items:", len(result["evidence"]))
print("Requires validation:", result["requires_validation"])