
from src.agents.contracts import AgentContext, AgentResult
from src.agents.cost_analysis_analyzer import analyze_query_cost


AGENT_NAME = "cost_analysis_agent"


def run_cost_analysis_agent(context: AgentContext) -> AgentResult:
    try:
        plan_tree = context.get("plan_tree")

        if plan_tree is None:
            plan_tree = context["plan_features"].get("plan_tree")

        analysis = analyze_query_cost(plan_tree)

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

        def add_finding(
            finding_type,
            description,
            observed_value,
            severity="medium",
        ):
            evidence_id = f"E{len(evidence) + 1}"

            evidence.append({
                "evidence_id": evidence_id,
                "source": "postgresql_estimated_execution_plan",
                "description": description,
                "observed_value": observed_value,
            })

            findings.append({
                "finding_type": finding_type,
                "description": description,
                "severity": severity,
                "evidence_refs": [evidence_id],
            })

        # Root plan cost
        add_finding(
            "estimated_plan_cost",
            "PostgreSQL estimated total plan cost.",
            analysis["root_total_cost"],
            "low",
        )

        # Expensive plan nodes
        for node in analysis["expensive_nodes"]:
            description = (
                f"{node['node_type']} has an estimated cost of "
                f"{node['total_cost']} at plan depth {node['depth']}."
            )

            add_finding(
                "high_cost_plan_node",
                description,
                node,
            )

        # Sequential scans
        for node in analysis["sequential_scans"]:
            description = (
                f"Sequential scan on relation "
                f"'{node['relation_name']}' with "
                f"{node['estimated_rows']} estimated rows."
            )

            add_finding(
                "sequential_scan",
                description,
                node,
                "low",
            )

        # Large intermediate results
        for node in analysis["large_intermediate_results"]:
            description = (
                f"{node['node_type']} produces an estimated "
                f"{node['estimated_rows']} rows."
            )

            add_finding(
                "large_intermediate_result",
                description,
                node,
            )

        # Generate a general analysis recommendation.
        if findings:
            recommendations.append({
                "recommendation_type": "execution_plan_investigation",
                "description": (
                    "Investigate the identified expensive plan operations "
                    "before selecting an optimization."
                ),
                "proposed_change": {
                    "action": "investigate_execution_plan",
                    "automatic_modification": False,
                },
                "expected_benefit": (
                    "Identify opportunities to reduce estimated query "
                    "execution cost."
                ),
                "potential_risks": [
                    "Changing a plan operation may increase execution time.",
                    "Estimated costs may not reflect actual runtime performance.",
                ],
                "evidence_refs": [
                    item["evidence_id"] for item in evidence
                ],
                "validation_requirements": [
                    "Inspect the relevant execution-plan nodes.",
                    "Compare estimated and actual rows using EXPLAIN ANALYZE.",
                    "Compare execution times before and after optimization.",
                ],
            })

        return {
            "agent_name": AGENT_NAME,
            "status": "success",
            "analysis_summary": (
                f"Cost analysis completed. Examined "
                f"{analysis['total_plan_nodes']} plan nodes and identified "
                f"{len(findings)} findings."
            ),
            "findings": findings,
            "recommendations": recommendations,
            "evidence": evidence,
            "risks": [
                "Estimated costs do not represent actual execution time.",
                "Sequential scans and large intermediate results are not "
                "necessarily inefficient.",
                "Recommendations require experimental validation.",
            ],
            "assumptions": analysis["limitations"],
            "requires_validation": bool(recommendations),
        }

    except Exception as error:
        return {
            "agent_name": AGENT_NAME,
            "status": "error",
            "analysis_summary": f"Cost Analysis Agent failed: {str(error)}",
            "findings": [],
            "recommendations": [],
            "evidence": [],
            "risks": [],
            "assumptions": ["Inspect the execution plan and agent input."],
            "requires_validation": False,
        }
