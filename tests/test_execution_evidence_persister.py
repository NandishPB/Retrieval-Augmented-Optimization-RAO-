
import unittest
from unittest.mock import MagicMock, patch

from src.feedback.execution_evidence_persister import (
    _prepare_measurements,
    persist_optimized_evidence,
)


def make_measurement(run_number):
    return {
        "run_number": run_number,
        "planning_time_ms": 2.5 + run_number,
        "execution_time_ms": 80.0 + run_number,
        "total_time_ms": 82.5 + run_number,
        "plan": {
            "Plan": {
                "Node Type": "Seq Scan",
                "Total Cost": 150.0,
                "Actual Rows": 100,
                "Actual Loops": 1,
                "Shared Hit Blocks": 250,
                "Shared Read Blocks": 20,
            },
            "Planning Time": 3.5,
            "Execution Time": 81.0,
        },
    }


class TestExecutionEvidencePersister(unittest.TestCase):

    def test_prepare_measurements(self):
        measurements = [
            make_measurement(2),
            make_measurement(1),
        ]

        result = _prepare_measurements(measurements)

        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["run_number"], 1)
        self.assertEqual(result[1]["run_number"], 2)

        self.assertEqual(result[0]["rows_returned"], 100)
        self.assertEqual(result[0]["buffers_hit"], 250)
        self.assertEqual(result[0]["buffers_read"], 20)

    def test_rejects_empty_measurements(self):
        with self.assertRaises(ValueError):
            _prepare_measurements([])

    def test_rejects_duplicate_run_numbers(self):
        with self.assertRaises(ValueError):
            _prepare_measurements([
                make_measurement(1),
                make_measurement(1),
            ])

    def test_rejects_missing_plan(self):
        measurement = make_measurement(1)
        measurement["plan"] = {}

        with self.assertRaises(ValueError):
            _prepare_measurements([measurement])

    def test_preserves_missing_statistics_as_none(self):
        measurement = make_measurement(1)
        measurement["plan"]["Plan"].pop("Actual Rows")
        measurement["plan"]["Plan"].pop("Shared Hit Blocks")
        measurement["plan"]["Plan"].pop("Shared Read Blocks")

        result = _prepare_measurements([measurement])

        self.assertIsNone(result[0]["rows_returned"])
        self.assertIsNone(result[0]["buffers_hit"])
        self.assertIsNone(result[0]["buffers_read"])

    @patch("src.feedback.execution_evidence_persister.get_connection")
    def test_persist_optimized_evidence(self, mock_get_connection):

        mock_conn = MagicMock()
        mock_cursor = MagicMock()

        mock_get_connection.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

        mock_cursor.fetchone.side_effect = [
            (801,),  # plan_id
            (901,),  # measurement_id 1
            (902,),  # measurement_id 2
            (903,),  # measurement_id 3
        ]

        result = persist_optimized_evidence(
            query_id=101,
            instance_id=201,
            experiment_id=701,
            measurements=[
                make_measurement(1),
                make_measurement(2),
                make_measurement(3),
            ],
        )

        self.assertEqual(result["plan_id"], 801)
        self.assertEqual(result["measurement_ids"], [901, 902, 903])
        self.assertEqual(result["measurement_count"], 3)

        self.assertEqual(mock_cursor.execute.call_count, 4)

        # First database operation inserts the plan.
        plan_sql, plan_params = mock_cursor.execute.call_args_list[0].args

        self.assertIn("rao.execution_plans", plan_sql)
        self.assertEqual(plan_params[0], 101)
        self.assertEqual(plan_params[1], 201)
        self.assertEqual(plan_params[2], 701)

        # Remaining operations insert individual measurements.
        for call in mock_cursor.execute.call_args_list[1:]:
            sql, params = call.args

            self.assertIn("rao.execution_measurements", sql)
            self.assertEqual(params[0], 101)
            self.assertEqual(params[1], 201)
            self.assertEqual(params[2], 701)
            self.assertEqual(params[3], 801)
            self.assertEqual(params[4], "optimized_experiment")


if __name__ == "__main__":
    unittest.main()
