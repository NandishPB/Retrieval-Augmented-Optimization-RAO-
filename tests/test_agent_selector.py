
from pathlib import Path

from src.analysis.query_analyzer import analyze_query
from src.router.agent_selector import select_agents_rule_based


query = Path(
    "datasets/job/queries/job/10a.sql"
).read_text(encoding="utf-8")

analysis = analyze_query(query)

result = select_agents_rule_based(
    analysis["structural_features"],
    analysis["plan_features"]
)

print("========== STAGE 2 AGENT SELECTION ==========")

print("Selection method:", result["selection_method"])
print("Selected agent count:", result["selected_agent_count"])

for agent in result["selected_agents"]:
    print(f"\nAgent: {agent['agent_name']}")
    print(f"Reason: {agent['reason']}")

