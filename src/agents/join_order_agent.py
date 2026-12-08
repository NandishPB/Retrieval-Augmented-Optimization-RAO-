
from src.agents.contracts import (
    AgentContext,
    AgentResult,
    EvidenceItem,
    Finding,
    Recommendation,
)

from src.agents.join_order_analyzer import analyze_join_order


AGENT_NAME = "join_order_agent"


def _empty_result(
    status: str,
    summary: str,
    assumptions: list[str] | None = None,
) -> AgentResult:
    """Create a standardized result when no recommendation is produced."""

    return {
        "agent_name": AGENT_NAME,
        "status": status,
        "analysis_summary": summary,
        "findings": [],
        "recommendations": [],
        "evidence": [],
        "risks": [],
        "assumptions": assumptions or [],
        "requires_validation": False,
    }


def run_join_order_agent(context: AgentContext) -> AgentResult:
    """
    Analyze the PostgreSQL join plan and produce a candidate
    join-order recommendation when sufficient evidence exists.
    """

    try:
        query = context["raw_query"]

        plan_features = context["plan_features"]

        # Prefer the explicitly supplied plan tree.
        # Fall back to the tree included in plan_features.
        plan_tree = context.get("plan_tree")

        if plan_tree is None:
            plan_tree = plan_features.get("plan_tree")

        if not plan_tree:
            return _empty_result(
                status="insufficient_evidence",
                summary="Execution-plan tree was not provided.",
                assumptions=[
                    "Join-order analysis requires the recursive PostgreSQL plan tree."
                ],
            )

        analysis = analyze_join_order(query, plan_tree)

        if analysis["status"] != "success":
            return _empty_result(
                status=analysis["status"],
                summary=analysis["reason"],
                assumptions=[
                    "No join-order recommendation was generated."
                ],
            )

        # -------------------------------------------------
        # Construct evidence
        # -------------------------------------------------

        evidence: list[EvidenceItem] = []

        for alias, details in analysis[
            "base_relation_estimates"
        ].items():

            evidence.append({
                "evidence_id": f"E{len(evidence) + 1}",
                "source": "postgresql_execution_plan",
                "description": (
                    f"Estimated rows for relation alias '{alias}'."
                ),
                "observed_value": details["estimated_rows"],
                "location": alias,
            })

        for join_node in analysis["join_nodes"]:

            evidence.append({
                "evidence_id": f"E{len(evidence) + 1}",
                "source": "postgresql_execution_plan",
                "description": (
                    f"{join_node['node_type']} at plan depth "
                    f"{join_node['depth']}."
                ),
                "observed_value": {
                    "estimated_rows": join_node["estimated_rows"],
                    "total_cost": join_node["total_cost"],
                },
            })

        evidence_refs = [
            item["evidence_id"] for item in evidence
        ]

        # -------------------------------------------------
        # Construct finding
        # -------------------------------------------------

        finding: Finding = {
            "finding_type": "candidate_join_order",
            "description": (
                "A candidate alternative join order was generated "
                "using estimated base-relation cardinalities. "
                "Its performance advantage has not yet been established."
            ),
            "severity": "medium",
            "evidence_refs": evidence_refs,
        }

        # -------------------------------------------------
        # Construct recommendation
        # -------------------------------------------------

        recommendation: Recommendation = {
            "recommendation_type": "join_order_hint",
            "description": (
                "Evaluate an alternative left-deep join order "
                "based on estimated base-relation cardinalities."
            ),
            "proposed_change": {
                "hint_type": analysis["hint_type"],
                "hint_text": analysis["candidate_hint"],
                "table_aliases": analysis["candidate_join_order"],
                "requires_pg_hint_plan": True,
            },
            "expected_benefit": (
                "Potential reduction in intermediate join costs. "
                "Actual improvement must be established experimentally."
            ),
            "potential_risks": [
                "The candidate join order may perform worse than the native plan.",
                "Estimated base-table cardinalities may not reflect actual data distribution.",
                "The hint requires pg_hint_plan for execution.",
            ],
            "evidence_refs": evidence_refs,
            "validation_requirements": [
                "Verify pg_hint_plan availability.",
                "Confirm that PostgreSQL recognizes the proposed hint.",
                "Compare the hinted and native execution plans.",
                "Verify query-result equivalence.",
                "Benchmark execution time under comparable conditions.",
            ],
        }

        # -------------------------------------------------
        # Return standardized agent result
        # -------------------------------------------------

        return {
            "agent_name": AGENT_NAME,
            "status": "success",
            "analysis_summary": (
                "Join-order analysis completed. A candidate "
                "join-order hint was generated for experimental validation."
            ),
            "findings": [finding],
            "recommendations": [recommendation],
            "evidence": evidence,
            "risks": [
                "The candidate ordering is heuristic and is not proven optimal.",
                "The pg_hint_plan extension is not currently available.",
            ],
            "assumptions": analysis["limitations"],
            "requires_validation": True,
        }

    except Exception as error:
        return _empty_result(
            status="error",
            summary=f"Join Order Agent failed: {str(error)}",
            assumptions=[
                "Inspect the query, execution plan, and agent input."
            ],
        )
