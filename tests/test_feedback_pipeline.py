
import unittest
from unittest.mock import patch

from src.feedback.feedback_pipeline import run_feedback_pipeline


class TestFeedbackPipeline(unittest.TestCase):

    def setUp(self):
        self.recommendation = {
            "recommendation_type": "index_creation",
            "description": "Create an index on title.production_year.",
            "proposed_change": {
                "sql": (
                    "CREATE INDEX idx_test "
                    "ON public.title (production_year)"
                )
            },
        }

        self.context = {
            "query": "SELECT * FROM title",
        }

        self.supervisor_result = {
            "status": "success",
            "agent_results": [
                {
                    "agent_name": "index_recommendation_agent",
                    "recommendations": [
                        self.recommendation
                    ],
                }
            ],
        }

        self.persisted_recommendations = [
            {
                "recommendation_id": 101,
                "query_id": 10,
                "agent_name": "index_recommendation_agent",
                "recommendation_type": "index_creation",
            }
        ]

    @patch(
        "src.feedback.feedback_pipeline.persist_recommendations"
    )
    def test_recommendations_are_persisted_without_execution(
        self,
        mock_persist,
    ):
        mock_persist.return_value = self.persisted_recommendations

        result = run_feedback_pipeline(
            context=self.context,
            supervisor_result=self.supervisor_result,
            original_query="SELECT * FROM title",
        )

        mock_persist.assert_called_once()

        self.assertEqual(
            result["status"],
            "recommendations_persisted",
        )

        self.assertIsNone(result["experiment"])

    @patch(
        "src.feedback.feedback_pipeline.execute_recommendation"
    )
    @patch(
        "src.feedback.feedback_pipeline.persist_recommendations"
    )
    def test_no_recommendation_is_executed_automatically(
        self,
        mock_persist,
        mock_execute,
    ):
        mock_persist.return_value = self.persisted_recommendations

        run_feedback_pipeline(
            context=self.context,
            supervisor_result=self.supervisor_result,
            original_query="SELECT * FROM title",
        )

        mock_execute.assert_not_called()

    @patch(
        "src.feedback.feedback_pipeline._get_baseline_measurements"
    )
    @patch(
        "src.feedback.feedback_pipeline.create_experiment"
    )
    @patch(
        "src.feedback.feedback_pipeline.execute_recommendation"
    )
    @patch(
        "src.feedback.feedback_pipeline.persist_recommendations"
    )
    def test_selected_recommendation_requires_three_baseline_runs(
        self,
        mock_persist,
        mock_execute,
        mock_create,
        mock_baseline,
    ):
        mock_persist.return_value = self.persisted_recommendations
        mock_create.return_value = 501

        mock_baseline.side_effect = ValueError(
            "At least three baseline measurements are required."
        )

        with self.assertRaisesRegex(
            ValueError,
            "At least three baseline measurements",
        ):
            run_feedback_pipeline(
                context=self.context,
                supervisor_result=self.supervisor_result,
                original_query="SELECT * FROM title",
                instance_id=10,
                recommendation_to_execute=self.recommendation,
            )

        mock_create.assert_not_called()
        mock_execute.assert_not_called()

    @patch(
        "src.feedback.feedback_pipeline.execute_recommendation"
    )
    @patch(
        "src.feedback.feedback_pipeline._get_baseline_measurements"
    )
    @patch(
        "src.feedback.feedback_pipeline.mark_experiment_running"
    )
    @patch(
        "src.feedback.feedback_pipeline.create_experiment"
    )
    @patch(
        "src.feedback.feedback_pipeline.persist_recommendations"
    )
    def test_selected_recommendation_is_executed(
        self,
        mock_persist,
        mock_create,
        mock_mark_running,
        mock_baseline,
        mock_execute,
    ):
        mock_persist.return_value = self.persisted_recommendations
        mock_create.return_value = 501

        mock_baseline.return_value = [
            {
                "planning_time_ms": 1.0,
                "execution_time_ms": 10.0,
            },
            {
                "planning_time_ms": 1.1,
                "execution_time_ms": 11.0,
            },
            {
                "planning_time_ms": 1.2,
                "execution_time_ms": 12.0,
            },
        ]

        mock_execute.return_value = {
            "status": "failed",
            "decision": "inconclusive",
            "rollback_performed": True,
            "error": "Mocked experiment failure",
        }

        with patch(
            "src.feedback.feedback_pipeline.finalize_experiment"
        ) as mock_finalize:

            result = run_feedback_pipeline(
                context=self.context,
                supervisor_result=self.supervisor_result,
                original_query="SELECT * FROM title",
                instance_id=10,
                recommendation_to_execute=self.recommendation,
            )

        mock_create.assert_called_once()
        mock_mark_running.assert_called_once_with(501)
        mock_baseline.assert_called_once_with(query_id=10, instance_id=10)
        mock_execute.assert_called_once()

        self.assertEqual(result["status"], "failed")
        mock_finalize.assert_called_once()

    @patch(
        "src.feedback.feedback_pipeline.persist_recommendations"
    )
    def test_execution_requires_instance_id(
        self,
        mock_persist,
    ):
        mock_persist.return_value = self.persisted_recommendations

        with self.assertRaisesRegex(
            ValueError,
            "instance_id is required",
        ):
            run_feedback_pipeline(
                context=self.context,
                supervisor_result=self.supervisor_result,
                original_query="SELECT * FROM title",
                recommendation_to_execute=self.recommendation,
            )

    @patch(
        "src.feedback.feedback_pipeline.finalize_experiment"
    )
    @patch(
        "src.feedback.feedback_pipeline.persist_validation_result"
    )
    @patch(
        "src.feedback.feedback_pipeline.get_validation_applicability"
    )
    @patch(
        "src.feedback.feedback_pipeline.validate_sql"
    )
    @patch(
        "src.feedback.feedback_pipeline.persist_optimized_evidence"
    )
    @patch(
        "src.feedback.feedback_pipeline.execute_recommendation"
    )
    @patch(
        "src.feedback.feedback_pipeline._get_baseline_measurements"
    )
    @patch(
        "src.feedback.feedback_pipeline.mark_experiment_running"
    )
    @patch(
        "src.feedback.feedback_pipeline.create_experiment"
    )
    @patch(
        "src.feedback.feedback_pipeline.persist_recommendations"
    )
    def test_successful_experiment_persists_all_results(
        self,
        mock_persist_recommendations,
        mock_create_experiment,
        mock_mark_running,
        mock_get_baseline,
        mock_execute,
        mock_persist_evidence,
        mock_validate_sql,
        mock_applicability,
        mock_persist_validation,
        mock_finalize,
    ):
        mock_persist_recommendations.return_value = (
            self.persisted_recommendations
        )

        mock_create_experiment.return_value = 501

        mock_get_baseline.return_value = [
            {
                "planning_time_ms": 1.0,
                "execution_time_ms": 10.0,
            },
            {
                "planning_time_ms": 1.1,
                "execution_time_ms": 11.0,
            },
            {
                "planning_time_ms": 1.2,
                "execution_time_ms": 12.0,
            },
        ]

        optimized_measurements = [
            {
                "planning_time_ms": 0.8,
                "execution_time_ms": 8.0,
                "plan": {"Plan": {"Node Type": "Index Scan"}},
            },
            {
                "planning_time_ms": 0.9,
                "execution_time_ms": 8.5,
                "plan": {"Plan": {"Node Type": "Index Scan"}},
            },
            {
                "planning_time_ms": 0.85,
                "execution_time_ms": 8.2,
                "plan": {"Plan": {"Node Type": "Index Scan"}},
            },
        ]

        mock_execute.return_value = {
            "status": "completed",
            "decision": "accepted",
            "rollback_performed": True,
            "index_persisted": False,
            "experiment": {
                "status": "completed",
                "measurements": optimized_measurements,
                "index_creation_time_ms": 15.5,
                "rollback_performed": True,
                "index_persisted": False,
            },
            "performance_validation": {
                "status": "passed",
                "message": "Performance improved.",
                "details": {
                    "regression_detected": False,
                },
            },
        }

        mock_persist_evidence.return_value = {
            "plan_id": 701,
            "measurement_ids": [801, 802, 803],
            "measurement_count": 3,
            "median_planning_time_ms": 0.85,
            "median_execution_time_ms": 8.2,
        }

        mock_validate_sql.return_value = {
            "status": "passed",
            "message": "SQL validation passed.",
            "details": {},
        }

        mock_applicability.return_value = {
            "sql": True,
            "semantic": False,
            "plan": True,
            "performance": True,
        }

        mock_persist_validation.return_value = 901

        result = run_feedback_pipeline(
            context=self.context,
            supervisor_result=self.supervisor_result,
            original_query="SELECT * FROM title",
            instance_id=10,
            recommendation_to_execute=self.recommendation,
        )

        self.assertEqual(result["status"], "completed")

        experiment_result = result["experiment"]

        self.assertEqual(
            experiment_result["experiment_id"],
            501,
        )

        self.assertEqual(
            experiment_result["decision"],
            "accepted",
        )

        self.assertEqual(
            experiment_result["validation_id"],
            901,
        )

        mock_persist_evidence.assert_called_once()
        mock_persist_validation.assert_called_once()

        mock_finalize.assert_called_once()

        finalization_arguments = mock_finalize.call_args.kwargs

        self.assertEqual(
            finalization_arguments["execution_status"],
            "completed",
        )

        self.assertEqual(
            finalization_arguments["decision"],
            "accepted",
        )

        self.assertEqual(
            finalization_arguments["index_creation_time_ms"],
            15.5,
        )

        self.assertTrue(
            finalization_arguments["rollback_performed"]
        )

if __name__ == "__main__":
    unittest.main()
