
from pathlib import Path

from src.analysis.query_analyzer import analyze_query

from src.agents.join_order_agent import run_join_order_agent
from src.agents.sql_rewrite_agent import run_sql_rewrite_agent
from src.agents.index_recommendation_agent import (
    run_index_recommendation_agent,
)
from src.agents.cost_analysis_agent import run_cost_analysis_agent

from src.agents.supervisor import run_supervisor


# --------------------------------------------------
# 1. Load and analyze JOB 10a
# --------------------------------------------------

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


# --------------------------------------------------
# 2. Execute all four specialist agents
# --------------------------------------------------

agent_functions = [
    run_join_order_agent,
    run_sql_rewrite_agent,
    run_index_recommendation_agent,
    run_cost_analysis_agent,
]

agent_results = []

print("\n========== SPECIALIST AGENT EXECUTION ==========")

for agent_function in agent_functions:

    result = agent_function(context)
    agent_results.append(result)

    print(f"\nAgent: {result['agent_name']}")
    print("Status:", result["status"])
    print("Findings:", len(result["findings"]))
    print("Recommendations:", len(result["recommendations"]))
    print("Evidence:", len(result["evidence"]))


# --------------------------------------------------
# 3. Pass agent outputs to Supervisor
# --------------------------------------------------

supervisor_result = run_supervisor(agent_results)


# --------------------------------------------------
# 4. Display consolidated result
# --------------------------------------------------

print("\n========== SUPERVISOR RESULT ==========")

print("Status:", supervisor_result["status"])
print("Summary:", supervisor_result["analysis_summary"])

print("\n========== CONSOLIDATED COUNTS ==========")

print("Agents processed:", len(supervisor_result["agent_results"]))
print("Findings:", len(supervisor_result["findings"]))
print("Recommendations:", len(supervisor_result["recommendations"]))
print("Evidence:", len(supervisor_result["evidence"]))

print("\n========== CONSOLIDATED RECOMMENDATIONS ==========")

for recommendation in supervisor_result["recommendations"]:

    print("\nAgent recommendation:")
    print("Type:", recommendation["recommendation_type"])
    print("Description:", recommendation["description"])
    print("Evidence references:", recommendation["evidence_refs"])


# --------------------------------------------------
# 5. Verify evidence references
# --------------------------------------------------

evidence_ids = {
    item["evidence_id"]
    for item in supervisor_result["evidence"]
}

all_references = []

for finding in supervisor_result["findings"]:
    all_references.extend(finding["evidence_refs"])

for recommendation in supervisor_result["recommendations"]:
    all_references.extend(recommendation["evidence_refs"])

unresolved_references = [
    ref for ref in all_references
    if ref not in evidence_ids
]

print("\n========== EVIDENCE REFERENCE CHECK ==========")

print("Unique evidence IDs:", len(evidence_ids))
print("Total evidence references:", len(all_references))
print("Unresolved references:", unresolved_references)

print("\n========== FINAL VALIDATION ==========")

print(
    "Requires validation:",
    supervisor_result["requires_validation"]
)

print("Potential conflicts:", len(supervisor_result["conflicts"]))
