
import unittest
from unittest.mock import patch

from src.execution.execution_manager import execute_recommendation


class TestExecutionManager(unittest.TestCase):

    def setUp(self):
        self.recommendation = {
            "recommendation_type": "index_creation",
            "proposed_change": {
                "sql": 'CREATE INDEX ON "public"."title" ("production_year");'
            },
        }

        self.baseline = [
            {
                "planning_time_ms": 2.0,
                "execution_time_ms": 20.0,
                "total_time_ms": 22.0,
                "execution_success": True,
            }
            for _ in range(3)
        ]

        self.eligibility = {
            "eligible": True,
            "candidate_sql": self.recommendation["proposed_change"]["sql"],
        }

        self.experiment = {
            "status": "completed",
            "measurements": self.baseline,
            "rollback_performed": True,
            "index_persisted": False,
        }

    @patch("src.execution.execution_manager.evaluate_index_experiment")
    @patch("src.execution.execution_manager.run_transactional_index_experiment")
    @patch("src.execution.execution_manager.assess_execution_eligibility")
    def test_successful_experiment(
        self, mock_eligibility, mock_experiment, mock_evaluation
    ):
        mock_eligibility.return_value = self.eligibility
        mock_experiment.return_value = self.experiment
        mock_evaluation.return_value = {"status": "passed"}

        result = execute_recommendation(
            self.recommendation,
            "SELECT title FROM title LIMIT 5;",
            self.baseline,
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["decision"], "accepted")
        self.assertTrue(result["rollback_performed"])
        self.assertFalse(result["index_persisted"])

    @patch("src.execution.execution_manager.assess_execution_eligibility")
    def test_ineligible_recommendation(self, mock_eligibility):
        mock_eligibility.return_value = {"eligible": False}

        result = execute_recommendation(
            self.recommendation,
            "SELECT title FROM title;",
            self.baseline,
        )

        self.assertEqual(result["status"], "not_executable")
        self.assertEqual(result["decision"], "not_applicable")

    @patch("src.execution.execution_manager.evaluate_index_experiment")
    @patch("src.execution.execution_manager.run_transactional_index_experiment")
    @patch("src.execution.execution_manager.assess_execution_eligibility")
    def test_failed_experiment(
        self, mock_eligibility, mock_experiment, mock_evaluation
    ):
        mock_eligibility.return_value = self.eligibility
        mock_experiment.return_value = {
            "status": "failed",
            "rollback_performed": True,
            "error": "Simulated failure",
        }

        result = execute_recommendation(
            self.recommendation,
            "SELECT title FROM title;",
            self.baseline,
        )

        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["decision"], "inconclusive")
        mock_evaluation.assert_not_called()

    @patch("src.execution.execution_manager.evaluate_index_experiment")
    @patch("src.execution.execution_manager.run_transactional_index_experiment")
    @patch("src.execution.execution_manager.assess_execution_eligibility")
    def test_performance_rejection(
        self, mock_eligibility, mock_experiment, mock_evaluation
    ):
        mock_eligibility.return_value = self.eligibility
        mock_experiment.return_value = self.experiment
        mock_evaluation.return_value = {"status": "failed"}

        result = execute_recommendation(
            self.recommendation,
            "SELECT title FROM title;",
            self.baseline,
        )

        self.assertEqual(result["decision"], "rejected")


if __name__ == "__main__":
    unittest.main()
