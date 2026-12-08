
from src.agents.contracts import (
    AgentResult,
    SupervisorResult,
)


def run_supervisor(
    agent_results: list[AgentResult],
) -> SupervisorResult:
    """
    Consolidate outputs from specialist optimization agents.

    The Supervisor does not execute agents or validate
    optimization recommendations. It consolidates their
    findings and prepares a unified result for validation.
    """

    # --------------------------------------------------
    # 1. Handle empty input
    # --------------------------------------------------

    if not agent_results:
        return {
            "status": "error",
            "analysis_summary": (
                "Supervisor received no specialist-agent results."
            ),
            "agent_results": [],
            "findings": [],
            "recommendations": [],
            "evidence": [],
            "conflicts": [],
            "risks": [],
            "assumptions": [
                "At least one specialist-agent result is required."
            ],
            "requires_validation": False,
        }

    # --------------------------------------------------
    # 2. Initialize consolidated collections
    # --------------------------------------------------

    consolidated_findings = []
    consolidated_recommendations = []
    consolidated_evidence = []

    all_risks = []
    all_assumptions = []
    conflicts = []

    successful_agents = 0
    failed_agents = 0
    # agents_with_recommendations = 0

    # --------------------------------------------------
    # 3. Process each specialist-agent result
    # --------------------------------------------------

    for result in agent_results:

        agent_name = result["agent_name"]
        agent_status = result["status"]

        if agent_status == "error":
            failed_agents += 1
        else:
            successful_agents += 1

        # if result["recommendations"]:
        #     agents_with_recommendations += 1

        # ----------------------------------------------
        # 3.1 Namespace evidence IDs
        # ----------------------------------------------

        evidence_id_mapping = {}

        for item in result["evidence"]:

            old_id = item["evidence_id"]
            new_id = f"{agent_name}_{old_id}"

            evidence_id_mapping[old_id] = new_id

            updated_evidence = dict(item)
            updated_evidence["evidence_id"] = new_id

            consolidated_evidence.append(updated_evidence)

        # ----------------------------------------------
        # 3.2 Merge findings
        # ----------------------------------------------

        for finding in result["findings"]:

            updated_finding = dict(finding)

            updated_finding["evidence_refs"] = [
                evidence_id_mapping.get(ref, ref)
                for ref in finding["evidence_refs"]
            ]

            consolidated_findings.append(updated_finding)

        # ----------------------------------------------
        # 3.3 Merge recommendations
        # ----------------------------------------------

        for recommendation in result["recommendations"]:

            updated_recommendation = dict(recommendation)

            updated_recommendation["evidence_refs"] = [
                evidence_id_mapping.get(ref, ref)
                for ref in recommendation["evidence_refs"]
            ]

            consolidated_recommendations.append(
                updated_recommendation
            )

        # ----------------------------------------------
        # 3.4 Collect risks and assumptions
        # ----------------------------------------------

        for risk in result["risks"]:
            if risk not in all_risks:
                all_risks.append(risk)

        for assumption in result["assumptions"]:
            if assumption not in all_assumptions:
                all_assumptions.append(assumption)

    # --------------------------------------------------
    # 4. Check evidence-reference integrity
    # --------------------------------------------------

    available_evidence_ids = {
        item["evidence_id"]
        for item in consolidated_evidence
    }

    unresolved_evidence_refs = []

    for finding in consolidated_findings:
        for ref in finding["evidence_refs"]:
            if ref not in available_evidence_ids:
                unresolved_evidence_refs.append(ref)

    for recommendation in consolidated_recommendations:
        for ref in recommendation["evidence_refs"]:
            if ref not in available_evidence_ids:
                unresolved_evidence_refs.append(ref)

    unresolved_evidence_refs = sorted(
        set(unresolved_evidence_refs)
    )

    if unresolved_evidence_refs:
        all_risks.append(
            "Unresolved evidence references detected: "
            + ", ".join(unresolved_evidence_refs)
        )
    # --------------------------------------------------
    # 5. Determine overall status
    # --------------------------------------------------

    if failed_agents == len(agent_results):

        overall_status = "error"

    elif failed_agents > 0:

        overall_status = "partial_success"

    elif not consolidated_recommendations:

        overall_status = "no_recommendations"

    else:

        overall_status = "success"

    # --------------------------------------------------
    # 6. Determine validation requirement
    # --------------------------------------------------

    requires_validation = any(
        result["requires_validation"]
        for result in agent_results
    )

    # --------------------------------------------------
    # 7. Construct summary
    # --------------------------------------------------

    summary = (
        f"Supervisor processed {len(agent_results)} specialist agents. "
        f"{successful_agents} completed without errors and "
        f"{failed_agents} reported errors. "
        f"Consolidated {len(consolidated_findings)} findings and "
        f"{len(consolidated_recommendations)} recommendations."
    )

    # --------------------------------------------------
    # 8. Return consolidated result
    # --------------------------------------------------

    return {
        "status": overall_status,
        "analysis_summary": summary,
        "agent_results": agent_results,
        "findings": consolidated_findings,
        "recommendations": consolidated_recommendations,
        "evidence": consolidated_evidence,
        "conflicts": conflicts,
        "risks": all_risks,
        "assumptions": all_assumptions,
        "requires_validation": requires_validation,
    }
