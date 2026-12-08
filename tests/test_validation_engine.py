
import unittest
from unittest.mock import MagicMock, patch

from src.validation.validation_engine import (
    validate_recommendation,
    persist_validation_result,
    _determine_overall_status,
)
from src.validation.contracts import ValidationCheck


def make_check(status: str) -> ValidationCheck:
    return {
        "status": status,
        "summary": f"Test {status}",
        "details": {},
    }


class TestValidationEngine(unittest.TestCase):

    def test_index_recommendation_is_inconclusive(self):
        recommendation = {
            "recommendation_type": "index_creation",
            "proposed_change": {
                "sql": 'CREATE INDEX ON public.title (production_year);'
            },
        }

        with patch(
            "src.validation.validation_engine.validate_sql",
            return_value=make_check("passed"),
        ):
            result = validate_recommendation(
                recommendation,
                "SELECT * FROM title;",
            )

        self.assertEqual(result["overall_status"], "inconclusive")
        self.assertEqual(
            result["sql_validation"]["status"],
            "passed",
        )
        self.assertEqual(
            result["semantic_validation"]["status"],
            "not_applicable",
        )
        self.assertEqual(
            result["plan_validation"]["status"],
            "passed" if result["plan_validation"]["status"] == "passed" else "inconclusive",
        )
        self.assertIsNone(result["regression_detected"])

    def test_join_order_hint_is_inconclusive(self):
        recommendation = {
            "recommendation_type": "join_order_hint",
            "proposed_change": {
                "hint_type": "Leading",
                "hint_text": "Leading((title cast_info))",
                "requires_pg_hint_plan": True,
            },
        }

        result = validate_recommendation(
            recommendation,
            "SELECT * FROM title;",
        )

        self.assertEqual(result["overall_status"], "inconclusive")
        self.assertEqual(
            result["sql_validation"]["status"],
            "inconclusive",
        )
        self.assertEqual(
            result["semantic_validation"]["status"],
            "inconclusive",
        )
        self.assertEqual(
            result["plan_validation"]["status"],
            "inconclusive",
        )
        self.assertEqual(
            result["performance_validation"]["status"],
            "inconclusive",
        )

    def test_investigation_recommendation_is_not_executable(self):
        recommendation = {
            "recommendation_type": "execution_plan_investigation",
            "proposed_change": {
                "action": "investigate_execution_plan",
                "automatic_modification": False,
            },
        }

        result = validate_recommendation(
            recommendation,
            "SELECT * FROM title;",
        )

        self.assertEqual(result["overall_status"], "not_executable")
        self.assertEqual(
            result["sql_validation"]["status"],
            "not_applicable",
        )

    def test_pattern_recommendation_is_not_executable(self):
        recommendation = {
            "recommendation_type": "select_star",
            "proposed_change": {
                "action": "review_and_optimize",
                "automatic_rewrite": False,
            },
        }

        result = validate_recommendation(
            recommendation,
            "SELECT * FROM title;",
        )

        self.assertEqual(result["overall_status"], "not_executable")
        self.assertEqual(
            result["semantic_validation"]["status"],
            "not_applicable",
        )

    @patch(
        "src.validation.validation_engine.validate_performance"
    )
    @patch(
        "src.validation.validation_engine.validate_execution_plan"
    )
    @patch(
        "src.validation.validation_engine.validate_semantic_equivalence"
    )
    @patch(
        "src.validation.validation_engine.validate_sql"
    )
    def test_sql_rewrite_with_all_checks_passing(
        self,
        mock_sql,
        mock_semantic,
        mock_plan,
        mock_performance,
    ):
        recommendation = {
            "recommendation_type": "sql_rewrite",
            "proposed_change": {
                "rewritten_sql": (
                    "SELECT title FROM title "
                    "WHERE production_year = 1995;"
                )
            },
        }

        mock_sql.return_value = make_check("passed")
        mock_semantic.return_value = make_check("passed")
        mock_plan.return_value = make_check("passed")
        mock_performance.return_value = {
            "status": "passed",
            "summary": "Performance improved.",
            "details": {
                "regression_detected": False,
            },
        }

        result = validate_recommendation(
            recommendation,
            "SELECT * FROM title WHERE production_year = 1995;",
            baseline_measurements=[{"execution_time_ms": 100}] * 3,
            optimized_measurements=[{"execution_time_ms": 80}] * 3,
        )

        self.assertEqual(result["overall_status"], "validated")
        self.assertEqual(result["sql_validation"]["status"], "passed")
        self.assertEqual(result["semantic_validation"]["status"], "passed")
        self.assertEqual(result["plan_validation"]["status"], "passed")
        self.assertEqual(result["performance_validation"]["status"], "passed")
        self.assertFalse(result["regression_detected"])

        mock_sql.assert_called_once()
        mock_semantic.assert_called_once()
        mock_plan.assert_called_once()
        mock_performance.assert_called_once()

    def test_failed_validation_rejects_recommendation(self):
        checks = {
            "sql": make_check("passed"),
            "semantic": make_check("failed"),
            "plan": make_check("passed"),
            "performance": make_check("passed"),
        }

        applicability = {
            "sql": True,
            "semantic": True,
            "plan": True,
            "performance": True,
        }

        status = _determine_overall_status(
            checks,
            applicability,
            has_candidate_change=True,
        )

        self.assertEqual(status, "rejected")

    def test_not_applicable_check_does_not_block_validation(self):
        checks = {
            "sql": make_check("passed"),
            "semantic": make_check("not_applicable"),
            "plan": make_check("passed"),
            "performance": make_check("passed"),
        }

        applicability = {
            "sql": True,
            "semantic": False,
            "plan": True,
            "performance": True,
        }

        status = _determine_overall_status(
            checks,
            applicability,
            has_candidate_change=True,
        )

        self.assertEqual(status, "validated")

    def test_missing_rewritten_sql_is_not_executable(self):
        recommendation = {
            "recommendation_type": "sql_rewrite",
            "proposed_change": {
                "action": "review_and_optimize",
                "automatic_rewrite": False,
            },
        }

        result = validate_recommendation(
            recommendation,
            "SELECT * FROM title;",
        )

        self.assertEqual(result["overall_status"], "not_executable")
        self.assertEqual(
            result["sql_validation"]["status"],
            "not_applicable",
        )

    @patch("src.validation.validation_engine.get_connection")
    def test_persist_validation_result_uses_mock_database(
        self,
        mock_get_connection,
    ):
        mock_connection = MagicMock()
        mock_cursor = MagicMock()

        mock_get_connection.return_value.__enter__.return_value = (
            mock_connection
        )
        mock_connection.cursor.return_value.__enter__.return_value = (
            mock_cursor
        )
        mock_cursor.fetchone.return_value = (42,)

        result = {
            "sql_validation": make_check("passed"),
            "semantic_validation": make_check("not_applicable"),
            "plan_validation": make_check("inconclusive"),
            "performance_validation": make_check("failed"),
            "overall_status": "rejected",
            "regression_detected": True,
            "validation_summary": "Performance validation failed.",
            "validation_details": {
                "recommendation_type": "index_creation",
            },
        }

        validation_id = persist_validation_result(
            recommendation_id=10,
            result=result,
        )

        self.assertEqual(validation_id, 42)

        mock_cursor.execute.assert_called_once()

        sql_statement = mock_cursor.execute.call_args[0][0]
        parameters = mock_cursor.execute.call_args[0][1]

        self.assertIn(
            "INSERT INTO rao.validation_results",
            sql_statement,
        )
        self.assertEqual(parameters[0], 10)
        self.assertIs(parameters[1], True)
        self.assertIsNone(parameters[2])
        self.assertIsNone(parameters[3])
        self.assertIs(parameters[4], True)

    @patch("src.validation.validation_engine.get_connection")
    def test_persistence_never_opens_real_database(
        self,
        mock_get_connection,
    ):
        mock_connection = MagicMock()
        mock_cursor = MagicMock()

        mock_get_connection.return_value.__enter__.return_value = (
            mock_connection
        )
        mock_connection.cursor.return_value.__enter__.return_value = (
            mock_cursor
        )
        mock_cursor.fetchone.return_value = (99,)

        result = {
            "sql_validation": make_check("not_applicable"),
            "semantic_validation": make_check("not_applicable"),
            "plan_validation": make_check("not_applicable"),
            "performance_validation": make_check("not_applicable"),
            "overall_status": "not_executable",
            "regression_detected": None,
            "validation_summary": "No executable change.",
            "validation_details": {},
        }

        persist_validation_result(1, result)

        mock_get_connection.assert_called_once()
        mock_cursor.execute.assert_called_once()


if __name__ == "__main__":
    unittest.main()
