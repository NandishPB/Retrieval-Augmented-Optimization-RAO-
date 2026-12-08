
import unittest
from unittest.mock import MagicMock, patch

from src.validation.plan_validator import validate_execution_plan


class TestPlanValidator(unittest.TestCase):

    def run_with_mocked_plan(self, plan):
        connection_context = MagicMock()
        connection = connection_context.__enter__.return_value

        cursor_context = MagicMock()
        connection.cursor.return_value = cursor_context

        cursor = cursor_context.__enter__.return_value
        cursor.fetchone.return_value = (plan,)

        return patch(
            "src.validation.plan_validator.get_connection",
            return_value=connection_context,
        )

    def test_valid_execution_plan(self):
        plan = [
            {
                "Plan": {
                    "Node Type": "Seq Scan",
                    "Total Cost": 100.0,
                    "Plan Rows": 50,
                    "Plans": [
                        {
                            "Node Type": "Index Scan",
                            "Total Cost": 20.0,
                            "Plan Rows": 10,
                        }
                    ],
                }
            }
        ]

        with self.run_with_mocked_plan(plan):
            result = validate_execution_plan(
                "SELECT title FROM title;"
            )

        self.assertEqual(result["status"], "passed")
        self.assertEqual(
            result["details"]["root_node_type"],
            "Seq Scan",
        )
        self.assertEqual(
            result["details"]["plan_node_count"],
            2,
        )
        self.assertFalse(
            result["details"]["execution_performed"]
        )

    def test_empty_plan(self):
        with self.run_with_mocked_plan([]):
            result = validate_execution_plan(
                "SELECT title FROM title;"
            )

        self.assertEqual(result["status"], "failed")

    def test_invalid_plan_structure(self):
        plan = [{"Unexpected": {}}]

        with self.run_with_mocked_plan(plan):
            result = validate_execution_plan(
                "SELECT title FROM title;"
            )

        self.assertEqual(result["status"], "failed")

    def test_non_select_statement(self):
        result = validate_execution_plan(
            "DELETE FROM title;"
        )

        self.assertEqual(result["status"], "not_applicable")

    def test_missing_sql(self):
        result = validate_execution_plan(None)

        self.assertEqual(result["status"], "not_applicable")


if __name__ == "__main__":
    unittest.main()
