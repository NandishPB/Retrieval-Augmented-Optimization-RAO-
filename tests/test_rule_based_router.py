
from pathlib import Path

from src.router.rule_based_router import route_query


# Test 1: Simple query
simple_query = """
SELECT title
FROM title
WHERE production_year = 1995;
"""

print("========== PATH 1 TEST ==========")

result = route_query(simple_query)

print("Selected path:", result["selected_path"])
print("Optimization required:", result["requires_optimization"])

assert result["selected_path"] == 1
assert result["requires_optimization"] is False


# Test 2: JOB query
job_query = Path(
    "datasets/job/queries/job/10a.sql"
).read_text(encoding="utf-8")

print("\n========== PATH 3 + STAGE 2 TEST ==========")

result = route_query(job_query)

print("Selected path:", result["selected_path"])
print("Historical template found:",
      result["retrieval_result"]["match_found"])

print("Recommendation found:",
      result["retrieval_result"]["recommendation_found"])

print("Selection method:",
      result["agent_selection"]["selection_method"])

print("Selected agent count:",
      result["agent_selection"]["selected_agent_count"])

for agent in result["agent_selection"]["selected_agents"]:
    print("Agent:", agent["agent_name"])

assert result["selected_path"] == 3
assert result["agent_selection"]["selected_agent_count"] == 4

print("\nAll integrated router tests passed.")
