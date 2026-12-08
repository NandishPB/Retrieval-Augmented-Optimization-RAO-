
import unittest
from unittest.mock import MagicMock, patch

from src.feedback.recommendation_persister import persist_recommendations


class TestRecommendationPersister(unittest.TestCase):

    def setUp(self):
        self.context = {
            "raw_query": "SELECT * FROM title;",
            "normalized_query": "SELECT * FROM title",
            "query_fingerprint": "test_fingerprint_123",
            "query_type": "SELECT",
            "structural_features": {"table_count": 1},
            "plan_features": {},
        }

        self.supervisor_result = {
            "status": "success",
            "analysis_summary": "Test recommendations",
            "agent_results": [
                {
                    "agent_name": "index_recommendation_agent",
                    "status": "success",
                    "analysis_summary": "Index analysis",
                    "findings": [],
                    "recommendations": [
                        {
                            "recommendation_type": "index_creation",
                            "description": "Create an index",
                            "proposed_change": {
                                "sql": "CREATE INDEX ON title (production_year)"
                            },
                            "expected_benefit": "Improve filtering",
                            "potential_risks": [],
                            "evidence_refs": [],
                            "validation_requirements": ["performance"],
                        }
                    ],
                    "evidence": [],
                    "risks": [],
                    "assumptions": [],
                    "requires_validation": True,
                },
                {
                    "agent_name": "join_order_agent",
                    "status": "success",
                    "analysis_summary": "Join analysis",
                    "findings": [],
                    "recommendations": [
                        {
                            "recommendation_type": "join_order_hint",
                            "description": "Investigate join order",
                            "proposed_change": {"hint_text": "Leading((a b))"},
                            "expected_benefit": "Improve join planning",
                            "potential_risks": [],
                            "evidence_refs": [],
                            "validation_requirements": ["plan"],
                        }
                    ],
                    "evidence": [],
                    "risks": [],
                    "assumptions": [],
                    "requires_validation": True,
                },
            ],
            "findings": [],
            "recommendations": [],
            "evidence": [],
            "conflicts": [],
            "risks": [],
            "assumptions": [],
            "requires_validation": True,
        }

    @patch("src.feedback.recommendation_persister.get_connection")
    def test_persist_recommendations(self, mock_get_connection):

        mock_conn = MagicMock()
        mock_cursor = MagicMock()

        mock_get_connection.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

        mock_cursor.fetchone.side_effect = [
            (101,),  # query_id
            (501,),  # first recommendation_id
            (502,),  # second recommendation_id
        ]

        result = persist_recommendations(
            self.context,
            self.supervisor_result,
        )

        self.assertEqual(len(result), 2)

        self.assertEqual(result[0]["query_id"], 101)
        self.assertEqual(result[0]["recommendation_id"], 501)
        self.assertEqual(
            result[0]["agent_name"],
            "index_recommendation_agent",
        )

        self.assertEqual(result[1]["recommendation_id"], 502)
        self.assertEqual(
            result[1]["agent_name"],
            "join_order_agent",
        )

        self.assertEqual(mock_cursor.execute.call_count, 3)

    @patch("src.feedback.recommendation_persister.get_connection")
    def test_rejects_errored_supervisor_result(self, mock_get_connection):

        supervisor_result = self.supervisor_result.copy()
        supervisor_result["status"] = "error"

        with self.assertRaises(ValueError):
            persist_recommendations(
                self.context,
                supervisor_result,
            )

        mock_get_connection.assert_not_called()


if __name__ == "__main__":
    unittest.main()
