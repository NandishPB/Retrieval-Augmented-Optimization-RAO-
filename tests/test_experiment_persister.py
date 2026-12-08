
import unittest
from unittest.mock import MagicMock, patch

from src.feedback.experiment_persister import (
    create_experiment,
    mark_experiment_running,
    finalize_experiment,
)


class TestExperimentPersister(unittest.TestCase):

    @patch("src.feedback.experiment_persister.get_connection")
    def test_create_experiment(self, mock_get_connection):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()

        mock_get_connection.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_cursor.fetchone.return_value = (701,)

        result = create_experiment(
            recommendation_id=501,
            query_id=101,
            experiment_type="index_creation",
            instance_id=201,
        )

        self.assertEqual(result, 701)
        mock_cursor.execute.assert_called_once()

        sql, params = mock_cursor.execute.call_args.args

        self.assertIn("'eligible'", sql)
        self.assertEqual(params, (501, 101, 201, "index_creation"))

    @patch("src.feedback.experiment_persister.get_connection")
    def test_mark_experiment_running(self, mock_get_connection):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()

        mock_get_connection.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_cursor.fetchone.return_value = (701,)

        mark_experiment_running(701)

        mock_cursor.execute.assert_called_once()
        sql, params = mock_cursor.execute.call_args.args

        self.assertIn("'running'", sql)
        self.assertEqual(params, (701,))

    @patch("src.feedback.experiment_persister.get_connection")
    def test_mark_running_rejects_invalid_transition(self, mock_get_connection):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()

        mock_get_connection.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_cursor.fetchone.return_value = None

        with self.assertRaises(ValueError):
            mark_experiment_running(999)

    @patch("src.feedback.experiment_persister.get_connection")
    def test_finalize_experiment(self, mock_get_connection):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()

        mock_get_connection.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_cursor.fetchone.return_value = (701,)

        finalize_experiment(
            experiment_id=701,
            execution_status="completed",
            decision="accepted",
            rollback_performed=True,
            baseline_summary={"median_execution_ms": 100.0},
            optimized_summary={"median_execution_ms": 80.0},
            validation_summary={"overall_status": "validated"},
        )

        mock_cursor.execute.assert_called_once()
        sql, params = mock_cursor.execute.call_args.args

        self.assertIn("'running'", sql)
        self.assertEqual(params[0], "completed")
        self.assertEqual(params[1], "accepted")
        self.assertTrue(params[2])
        self.assertEqual(params[-1], 701)

    @patch("src.feedback.experiment_persister.get_connection")
    def test_finalize_rejects_invalid_transition(self, mock_get_connection):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()

        mock_get_connection.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_cursor.fetchone.return_value = None

        with self.assertRaises(ValueError):
            finalize_experiment(
                experiment_id=999,
                execution_status="failed",
                decision="inconclusive",
                rollback_performed=False,
            )


if __name__ == "__main__":
    unittest.main()
