
import unittest
from unittest.mock import ANY, patch

from src.orchestration.orchestrator import orchestrate_query


class TestOrchestrator(unittest.TestCase):

    # -----------------------------------------------------
    # Path 1: Native execution
    # -----------------------------------------------------

    @patch("src.orchestration.orchestrator.execute_native_query")
    @patch("src.orchestration.orchestrator.route_query")
    def test_path_1_native_execution(
        self,
        mock_router,
        mock_native_execution
    ):
        query = "SELECT title FROM title LIMIT 5;"

        mock_router.return_value = {
            "selected_path": 1,
            "routing_reason": "Simple query.",
            "requires_optimization": False,
            "query_features": {
                "query_type": "SELECT"
            }
        }

        mock_native_execution.return_value = {
            "columns": ["title"],
            "rows": [("Example Movie",)],
            "row_count": 1
        }

        result = orchestrate_query(query)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["selected_path"], 1)
        self.assertEqual(
            result["native_execution"]["row_count"],
            1
        )

        mock_native_execution.assert_called_once_with(query)

    # -----------------------------------------------------
    # Path 2: Historical retrieval
    # -----------------------------------------------------

    @patch("src.orchestration.orchestrator.route_query")
    def test_path_2_historical_retrieval(self, mock_router):

        query = "SELECT * FROM title;"

        retrieval_result = {
            "match_found": True,
            "recommendation_found": True,
            "recommendation": {
                "recommendation_id": 1,
                "recommendation_type": "test"
            },
            "validation": {
                "sql_valid": True,
                "semantic_equivalence": True,
                "plan_valid": True,
                "regression_detected": False
            }
        }

        mock_router.return_value = {
            "selected_path": 2,
            "routing_reason": "Validated historical recommendation found.",
            "requires_optimization": False,
            "retrieval_result": retrieval_result
        }

        with patch(
            "src.orchestration.orchestrator.execute_native_query"
        ) as mock_native_execution:

            result = orchestrate_query(query)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["selected_path"], 2)
        self.assertEqual(
            result["retrieval_result"],
            retrieval_result
        )

        mock_native_execution.assert_not_called()

    # -----------------------------------------------------
    # Path 3: Specialist agents, supervisor, and feedback
    # -----------------------------------------------------

    @patch("src.orchestration.orchestrator.run_feedback_pipeline")
    @patch("src.orchestration.orchestrator.run_supervisor")
    @patch("src.orchestration.orchestrator.run_cost_analysis_agent")
    @patch("src.orchestration.orchestrator.run_index_recommendation_agent")
    @patch("src.orchestration.orchestrator.run_sql_rewrite_agent")
    @patch("src.orchestration.orchestrator.run_join_order_agent")
    @patch("src.orchestration.orchestrator.generate_query_fingerprint")
    @patch("src.orchestration.orchestrator.normalize_query")
    @patch("src.orchestration.orchestrator.route_query")
    def test_path_3_selected_agents_and_supervisor(
        self,
        mock_router,
        mock_normalize,
        mock_fingerprint,
        mock_join_agent,
        mock_rewrite_agent,
        mock_index_agent,
        mock_cost_agent,
        mock_supervisor,
        mock_feedback_pipeline
    ):

        query = (
            "SELECT * FROM title "
            "JOIN movie_info ON title.id = movie_info.movie_id;"
        )

        query_features = {
            "query_type": "SELECT",
            "table_count": 2,
            "join_condition_count": 1
        }

        plan_features = {
            "total_cost": 100,
            "total_node_count": 5,
            "scan_node_count": 2,
            "plan_tree": {
                "node_type": "Hash Join"
            }
        }

        agent_selection = {
            "selection_method": "rule_based",
            "selected_agents": [
                {
                    "agent_name": "join_order_agent",
                    "reason": "Join conditions found."
                },
                {
                    "agent_name": "cost_analysis_agent",
                    "reason": "Plan cost found."
                }
            ],
            "selected_agent_count": 2
        }

        mock_router.return_value = {
            "selected_path": 3,
            "routing_reason": "Specialist analysis required.",
            "requires_optimization": True,
            "query_features": query_features,
            "plan_features": plan_features,
            "agent_selection": agent_selection
        }

        mock_normalize.return_value = "NORMALIZED QUERY"
        mock_fingerprint.return_value = "test-fingerprint"

        join_result = {
            "agent_name": "join_order_agent",
            "status": "success"
        }

        cost_result = {
            "agent_name": "cost_analysis_agent",
            "status": "success"
        }

        mock_join_agent.return_value = join_result
        mock_cost_agent.return_value = cost_result

        supervisor_result = {
            "status": "success",
            "findings": [],
            "recommendations": [],
            "evidence": [],
            "agent_results": [
                join_result,
                cost_result
            ]
        }

        mock_supervisor.return_value = supervisor_result

        feedback_result = {
            "status": "recommendations_persisted",
            "recommendations": []
        }

        mock_feedback_pipeline.return_value = feedback_result

        with patch.dict(
            "src.orchestration.orchestrator.AGENT_FUNCTIONS",
            {
                "join_order_agent": mock_join_agent,
                "cost_analysis_agent": mock_cost_agent
            }
        ):

            result = orchestrate_query(query)

        # Verify orchestration result.
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["selected_path"], 3)

        self.assertEqual(
            len(result["agent_selection"]["selected_agents"]),
            2
        )

        self.assertEqual(
            result["supervisor_result"],
            supervisor_result
        )

        self.assertEqual(
            result["feedback_result"],
            feedback_result
        )

        # Verify selected agents were executed.
        mock_join_agent.assert_called_once()
        mock_cost_agent.assert_called_once()

        # Verify unselected agents were not executed.
        mock_rewrite_agent.assert_not_called()
        mock_index_agent.assert_not_called()

        # Verify supervisor received both agent results.
        mock_supervisor.assert_called_once_with(
            [join_result, cost_result]
        )

        # Verify feedback pipeline received the supervisor output.
        mock_feedback_pipeline.assert_called_once_with(
            context=ANY,
            supervisor_result=supervisor_result,
            original_query=query
        )

        # Verify routing was performed only once.
        mock_router.assert_called_once_with(query)

    # -----------------------------------------------------
    # Error handling
    # -----------------------------------------------------

    @patch("src.orchestration.orchestrator.route_query")
    def test_invalid_routing_path(self, mock_router):

        mock_router.return_value = {
            "selected_path": 99,
            "routing_reason": "Invalid path.",
            "requires_optimization": False
        }

        result = orchestrate_query("SELECT 1;")

        self.assertEqual(result["status"], "error")
        self.assertIn(
            "Unsupported routing path",
            result["error"]
        )

    @patch("src.orchestration.orchestrator.route_query")
    def test_routing_exception(self, mock_router):

        mock_router.side_effect = RuntimeError(
            "Router execution failed."
        )

        result = orchestrate_query("SELECT 1;")

        self.assertEqual(result["status"], "error")
        self.assertIn(
            "Router execution failed",
            result["error"]
        )


if __name__ == "__main__":
    unittest.main()
