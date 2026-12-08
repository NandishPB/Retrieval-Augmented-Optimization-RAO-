
from src.agents.contracts import AgentContext, AgentResult
from src.agents.sql_rewrite_analyzer import analyze_sql_rewrite


AGENT_NAME = "sql_rewrite_agent"


def run_sql_rewrite_agent(context: AgentContext) -> AgentResult:
    try:
        query = context["raw_query"]

        analysis = analyze_sql_rewrite(query)

        if analysis["status"] != "success":
            return {
                "agent_name": AGENT_NAME,
                "status": analysis["status"],
                "analysis_summary": analysis["reason"],
                "findings": [],
                "recommendations": [],
                "evidence": [],
                "risks": [],
                "assumptions": [],
                "requires_validation": False,
            }

        findings = []
        recommendations = []
        evidence = []

        for index, item in enumerate(analysis["findings"], start=1):
            evidence_id = f"E{index}"

            evidence.append({
                "evidence_id": evidence_id,
                "source": "sqlglot_query_analysis",
                "description": item["description"],
                "location": item["finding_type"],
            })

            findings.append({
                "finding_type": item["finding_type"],
                "description": item["description"],
                "severity": item["severity"],
                "evidence_refs": [evidence_id],
            })

            recommendations.append({
                "recommendation_type": item["finding_type"],
                "description": item["description"],
                "proposed_change": {
                    "action": "review_and_optimize",
                    "automatic_rewrite": False,
                },
                "expected_benefit": (
                    "Potential reduction in unnecessary SQL processing. "
                    "Performance improvement is not guaranteed."
                ),
                "potential_risks": [
                    "An alternative query may change result semantics.",
                    "The detected pattern may not be a performance bottleneck.",
                ],
                "evidence_refs": [evidence_id],
                "validation_requirements": [
                    "Review the proposed transformation.",
                    "Verify semantic equivalence with the original query.",
                    "Compare PostgreSQL execution plans.",
                    "Benchmark execution performance.",
                ],
            })

        return {
            "agent_name": AGENT_NAME,
            "status": "success",
            "analysis_summary": (
                f"SQL rewrite analysis completed. "
                f"Identified {len(findings)} potential optimization "
                f"opportunity/opportunities."
            ),
            "findings": findings,
            "recommendations": recommendations,
            "evidence": evidence,
            "risks": [
                "Detected patterns do not guarantee performance improvement.",
                "All proposed rewrites require semantic-equivalence validation.",
            ],
            "assumptions": analysis["limitations"],
            "requires_validation": True,
        }

    except Exception as error:
        return {
            "agent_name": AGENT_NAME,
            "status": "error",
            "analysis_summary": f"SQL Rewrite Agent failed: {str(error)}",
            "findings": [],
            "recommendations": [],
            "evidence": [],
            "risks": [],
            "assumptions": ["Inspect the SQL query and agent input."],
            "requires_validation": False,
        }
