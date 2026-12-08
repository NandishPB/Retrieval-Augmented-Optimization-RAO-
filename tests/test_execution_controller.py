import unittest

from src.execution.execution_controller import (
    assess_execution_eligibility,
)


class TestExecutionController(unittest.TestCase):

    def make_recommendation(
        self,
        recommendation_type,
        proposed_change,
    ):
        return {
            "recommendation_type": recommendation_type,
            "description": "Test recommendation",
            "proposed_change": proposed_change,
            "expected_benefit": "Test benefit",
            "potential_risks": [],
            "evidence_refs": [],
            "validation_requirements": [],
        }

    def test_valid_index_recommendation(self):
        recommendation = self.make_recommendation(
            "index_creation",
            {
                "sql": (
                    "CREATE INDEX idx_test_title_year "
                    "ON public.title (production_year);"
                )
            },
        )

        result = assess_execution_eligibility(recommendation)

        self.assertEqual(result["status"], "eligible")
        self.assertTrue(result["eligible"])
        self.assertEqual(result["execution_scope"], "transactional")

    def test_unsupported_recommendation_type(self):
        recommendation = self.make_recommendation(
            "join_order_hint",
            {"hint_text": "Leading((a b))"},
        )

        result = assess_execution_eligibility(recommendation)

        self.assertEqual(result["status"], "not_executable")
        self.assertFalse(result["eligible"])

    def test_missing_candidate_sql(self):
        recommendation = self.make_recommendation(
            "index_creation",
            {},
        )

        result = assess_execution_eligibility(recommendation)

        self.assertEqual(result["status"], "not_executable")
        self.assertFalse(result["eligible"])

    def test_concurrent_index_rejected(self):
        recommendation = self.make_recommendation(
            "index_creation",
            {
                "sql": (
                    "CREATE INDEX CONCURRENTLY idx_test_title_year "
                    "ON public.title (production_year);"
                )
            },
        )

        result = assess_execution_eligibility(recommendation)

        self.assertEqual(result["status"], "not_executable")
        self.assertFalse(result["eligible"])

    def test_invalid_sql_rejected(self):
        recommendation = self.make_recommendation(
            "index_creation",
            {"sql": "CREATE INDEX ON"},
        )

        result = assess_execution_eligibility(recommendation)

        self.assertEqual(result["status"], "not_executable")
        self.assertFalse(result["eligible"])


if __name__ == "__main__":
    unittest.main()