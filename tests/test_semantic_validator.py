
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from src.validation.semantic_validator import (
    validate_semantic_equivalence,
)


class TestSemanticValidator(unittest.TestCase):

    def run_with_mocked_results(self, original_rows, proposed_rows):
        connection_context = MagicMock()
        connection = connection_context.__enter__.return_value

        transaction_context = MagicMock()
        connection.transaction.return_value = transaction_context

        cursor_context = MagicMock()
        connection.cursor.return_value = cursor_context

        cursor = cursor_context.__enter__.return_value
        cursor.description = [
            SimpleNamespace(name="title")
        ]

        cursor.fetchmany.side_effect = [
            original_rows,
            proposed_rows,
        ]

        return patch(
            "src.validation.semantic_validator.get_connection",
            return_value=connection_context,
        )

    def test_equivalent_unordered_results(self):
        original = [(1,), (2,), (2,)]
        proposed = [(2,), (1,), (2,)]

        with self.run_with_mocked_results(
            original, proposed
        ):
            result = validate_semantic_equivalence(
                "SELECT id FROM title;",
                "SELECT id FROM title;",
            )

        self.assertEqual(result["status"], "passed")
        self.assertEqual(
            result["details"]["comparison_mode"],
            "multiset",
        )

    def test_different_results(self):
        original = [(1,), (2,)]
        proposed = [(1,), (3,)]

        with self.run_with_mocked_results(
            original, proposed
        ):
            result = validate_semantic_equivalence(
                "SELECT id FROM title;",
                "SELECT id FROM title WHERE id > 0;",
            )

        self.assertEqual(result["status"], "failed")

    def test_ordered_results(self):
        original = [(1,), (2,)]
        proposed = [(2,), (1,)]

        with self.run_with_mocked_results(
            original, proposed
        ):
            result = validate_semantic_equivalence(
                "SELECT id FROM title ORDER BY id;",
                "SELECT id FROM title ORDER BY id;",
            )

        self.assertEqual(result["status"], "failed")
        self.assertEqual(
            result["details"]["comparison_mode"],
            "ordered",
        )

    def test_non_select_statement(self):
        result = validate_semantic_equivalence(
            "SELECT id FROM title;",
            "DELETE FROM title;",
        )

        self.assertEqual(result["status"], "failed")

    def test_missing_sql(self):
        result = validate_semantic_equivalence(
            "SELECT id FROM title;",
            None,
        )

        self.assertEqual(result["status"], "not_applicable")


if __name__ == "__main__":
    unittest.main()
