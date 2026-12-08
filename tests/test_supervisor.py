
import unittest

from src.agents.supervisor import run_supervisor


def create_agent_result(
    agent_name,
    status="success",
    recommendation_type="index_creation",
    table_name="title",
    column_name="production_year",
):
    """Create a synthetic specialist-agent result."""

    has_recommendation = status == "success"

    evidence = [{
        "evidence_id": "E1",
        "source": "test",
        "description": "Synthetic test evidence.",
    }]

    findings = [{
        "finding_type": "test_finding",
        "description": "Synthetic test finding.",
        "severity": "medium",
        "evidence_refs": ["E1"],
    }]

    recommendations = []

    if has_recommendation:
        recommendations.append({
            "recommendation_type": recommendation_type,
            "description": "Synthetic test recommendation.",
            "proposed_change": {
                "table_name": table_name,
                "column_name": column_name,
            },
            "expected_benefit": "Test benefit.",
            "potential_risks": [],
            "evidence_refs": ["E1"],
            "validation_requirements": ["Test validation."],
        })

    return {
        "agent_name": agent_name,
        "status": status,
        "analysis_summary": "Synthetic agent analysis.",
        "findings": findings if status == "success" else [],
        "recommendations": recommendations,
        "evidence": evidence if status == "success" else [],
        "risks": [],
        "assumptions": [],
        "requires_validation": has_recommendation,
    }


class TestSupervisor(unittest.TestCase):

    def test_empty_agent_results(self):
        result = run_supervisor([])

        self.assertEqual(result["status"], "error")
        self.assertEqual(result["agent_results"], [])
        self.assertFalse(result["requires_validation"])

    def test_evidence_ids_are_namespaced(self):
        agent_results = [
            create_agent_result("join_order_agent"),
            create_agent_result("index_recommendation_agent"),
        ]

        result = run_supervisor(agent_results)

        evidence_ids = [
            item["evidence_id"]
            for item in result["evidence"]
        ]

        self.assertEqual(
            evidence_ids,
            [
                "join_order_agent_E1",
                "index_recommendation_agent_E1",
            ],
        )

        for finding in result["findings"]:
            self.assertTrue(
                finding["evidence_refs"][0].startswith(
                    finding["evidence_refs"][0].split("_E")[0]
                )
            )

        self.assertEqual(
            result["recommendations"][0]["evidence_refs"],
            ["join_order_agent_E1"],
        )

        self.assertEqual(result["status"], "success")
        self.assertTrue(result["requires_validation"])

    def test_partial_success_when_agent_fails(self):
        agent_results = [
            create_agent_result("join_order_agent"),
            create_agent_result(
                "cost_analysis_agent",
                status="error",
            ),
        ]

        result = run_supervisor(agent_results)

        self.assertEqual(result["status"], "partial_success")
        self.assertEqual(len(result["recommendations"]), 1)

    def test_different_recommendation_types_are_not_automatically_conflicts(self):
        agent_results = [
            create_agent_result(
                 "agent_one",
                recommendation_type="index_creation",
            ),
            create_agent_result(
                "agent_two",
                recommendation_type="index_investigation",
            ),
        ]

        result = run_supervisor(agent_results)

        self.assertEqual(result["conflicts"], [])

    def test_unresolved_evidence_reference_is_reported(self):

        agent_result = create_agent_result("test_agent")

        agent_result["findings"][0]["evidence_refs"] = [
            "MISSING_EVIDENCE"
        ]

        result = run_supervisor([agent_result])

        self.assertIn(
            "Unresolved evidence references detected: "
            "MISSING_EVIDENCE",
            result["risks"]
        )    
if __name__ == "__main__":
    unittest.main()
