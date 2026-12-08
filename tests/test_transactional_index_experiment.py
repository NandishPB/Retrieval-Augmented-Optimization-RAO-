
import unittest
from unittest.mock import MagicMock, patch

from src.execution.transactional_index_experiment import (
    run_transactional_index_experiment,
)


CANDIDATE_SQL = (
    'CREATE INDEX ON "public"."title" ("production_year");'
)

ORIGINAL_QUERY = (
    "SELECT title FROM title "
    "WHERE production_year = 1995;"
)

TARGET = {
    "schema_name": "public",
    "table_name": "title",
    "column_name": "production_year",
}

EXPLAIN_RESULT = (
    [
        {
            "Plan": {
                "Node Type": "Index Scan",
                "Plan Rows": 10,
            },
            "Planning Time": 1.5,
            "Execution Time": 2.5,
        }
    ],
)


class TestTransactionalIndexExperiment(unittest.TestCase):

    def setUp(self):
        self.connection = MagicMock()
        self.cursor = MagicMock()

        self.connection.cursor.return_value.__enter__.return_value = (
            self.cursor
        )

        self.cursor.fetchone.return_value = EXPLAIN_RESULT

        self.inspection = {
            "status": "safe",
            "eligible": True,
            "target": TARGET,
        }

    @patch(
        "src.execution.transactional_index_experiment.inspect_index_candidate"
    )
    @patch(
        "src.execution.transactional_index_experiment.get_connection"
    )
    def test_successful_experiment_rolls_back(
        self,
        mock_get_connection,
        mock_inspect,
    ):
        mock_inspect.return_value = self.inspection
        mock_get_connection.return_value = self.connection

        result = run_transactional_index_experiment(
            CANDIDATE_SQL,
            ORIGINAL_QUERY,
            repetitions=3,
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["measurements"]), 3)
        self.assertTrue(result["rollback_performed"])
        self.assertFalse(result["index_persisted"])

        self.connection.rollback.assert_called_once()
        self.connection.close.assert_called_once()

    @patch(
        "src.execution.transactional_index_experiment.inspect_index_candidate"
    )
    @patch(
        "src.execution.transactional_index_experiment.get_connection"
    )
    def test_query_failure_rolls_back(
        self,
        mock_get_connection,
        mock_inspect,
    ):
        mock_inspect.return_value = self.inspection
        mock_get_connection.return_value = self.connection

        self.cursor.execute.side_effect = [
            None,  # BEGIN
            None,  # statement_timeout
            None,  # lock_timeout
            None,  # CREATE INDEX
            RuntimeError("Simulated query execution failure"),
        ]

        result = run_transactional_index_experiment(
            CANDIDATE_SQL,
            ORIGINAL_QUERY,
            repetitions=3,
        )

        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["rollback_performed"])
        self.assertFalse(result["index_persisted"])
        self.assertIn(
            "Simulated query execution failure",
            result["error"],
        )

        self.connection.rollback.assert_called_once()
        self.connection.close.assert_called_once()

    @patch(
        "src.execution.transactional_index_experiment.inspect_index_candidate"
    )
    def test_unsafe_index_candidate_is_rejected(
        self,
        mock_inspect,
    ):
        mock_inspect.return_value = {
            "status": "unsafe",
            "eligible": False,
        }

        result = run_transactional_index_experiment(
            CANDIDATE_SQL,
            ORIGINAL_QUERY,
            repetitions=3,
        )

        self.assertEqual(result["status"], "rejected")

    def test_insufficient_repetitions_are_rejected(self):
        result = run_transactional_index_experiment(
            CANDIDATE_SQL,
            ORIGINAL_QUERY,
            repetitions=2,
        )

        self.assertEqual(result["status"], "rejected")


if __name__ == "__main__":
    unittest.main()
