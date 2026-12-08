
from src.agents.contracts import AgentContext, AgentResult
from src.agents.index_recommendation_analyzer import (
    analyze_index_opportunities,
)


AGENT_NAME = "index_recommendation_agent"


def run_index_recommendation_agent(context: AgentContext) -> AgentResult:
    try:
        query = context["raw_query"]

        analysis = analyze_index_opportunities(query)

        if analysis["status"] == "no_op":
            return {
                "agent_name": AGENT_NAME,
                "status": "no_op",
                "analysis_summary": (
                    "No potential missing-index opportunities were identified."
                ),
                "findings": [],
                "recommendations": [],
                "evidence": [],
                "risks": [],
                "assumptions": analysis["limitations"],
                "requires_validation": False,
            }

        findings = []
        recommendations = []
        evidence = []

        for index, item in enumerate(
            analysis["recommendations"], start=1
        ):
            evidence_id = f"E{index}"

            description = (
                f"Column '{item['column_name']}' on table "
                f"'{item['table_name']}' is used in "
                f"{', '.join(item['usage'])} conditions, "
                "but no matching existing index was detected."
            )

            evidence.append({
                "evidence_id": evidence_id,
                "source": "postgresql_index_catalog_and_sql_analysis",
                "description": description,
                "observed_value": {
                    "table": item["table_name"],
                    "column": item["column_name"],
                    "usage": item["usage"],
                },
                "location": item["table_alias"],
            })

            findings.append({
                "finding_type": "potential_missing_index",
                "description": description,
                "severity": "medium",
                "evidence_refs": [evidence_id],
            })

            recommendations.append({
                "recommendation_type": "index_creation",
                "description": (
                    f"Evaluate an index on "
                    f"{item['table_name']}.{item['column_name']}."
                ),
                "proposed_change": {
                    "sql": item["suggested_index"],
                    "table_name": item["table_name"],
                    "column_name": item["column_name"],
                    "automatic_execution": False,
                },
                "expected_benefit": (
                    "Potential improvement in filtering or join performance. "
                    "Actual benefit depends on selectivity, table size, "
                    "and the PostgreSQL execution plan."
                ),
                "potential_risks": [
                    "Additional storage consumption.",
                    "Slower INSERT, UPDATE, and DELETE operations.",
                    "The index may not improve the query plan.",
                ],
                "evidence_refs": [evidence_id],
                "validation_requirements": [
                    "Verify that an equivalent index does not already exist.",
                    "Evaluate column selectivity and table size.",
                    "Compare execution plans before and after indexing.",
                    "Verify query-result equivalence.",
                    "Benchmark execution performance.",
                ],
            })

        return {
            "agent_name": AGENT_NAME,
            "status": "success",
            "analysis_summary": (
                f"Index analysis completed. Identified "
                f"{len(recommendations)} potential index recommendation(s)."
            ),
            "findings": findings,
            "recommendations": recommendations,
            "evidence": evidence,
            "risks": [
                "A missing index does not necessarily mean an index is beneficial.",
                "Index creation can increase storage and write overhead.",
                "Recommendations require experimental validation.",
            ],
            "assumptions": analysis["limitations"],
            "requires_validation": True,
        }

    except Exception as error:
        return {
            "agent_name": AGENT_NAME,
            "status": "error",
            "analysis_summary": (
                f"Index Recommendation Agent failed: {str(error)}"
            ),
            "findings": [],
            "recommendations": [],
            "evidence": [],
            "risks": [],
            "assumptions": [
                "Inspect the SQL query, database metadata, and connection."
            ],
            "requires_validation": False,
        }
