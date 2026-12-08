
from pathlib import Path

from src.analysis.query_analyzer import analyze_query
from src.agents.cost_analysis_agent import run_cost_analysis_agent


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

result = run_cost_analysis_agent(context)

print("\n========== COST ANALYSIS AGENT RESULT ==========")
print("Status:", result["status"])
print("Summary:", result["analysis_summary"])

print("\nFindings:")
for finding in result["findings"]:
    print("-", finding["finding_type"], ":", finding["description"])

print("\nRecommendations:")
for recommendation in result["recommendations"]:
    print("-", recommendation["description"])

print("\nEvidence items:", len(result["evidence"]))
print("Requires validation:", result["requires_validation"])
