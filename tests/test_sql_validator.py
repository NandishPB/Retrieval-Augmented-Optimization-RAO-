
import unittest
from unittest.mock import patch

from src.validation.sql_validator import validate_sql


class TestSQLValidator(unittest.TestCase):

    def test_valid_select(self):
        mock_connection = patch(
            "src.validation.sql_validator.get_connection"
        )

        with mock_connection as mock_get_connection:
            connection = mock_get_connection.return_value.__enter__.return_value
            cursor = connection.cursor.return_value.__enter__.return_value
            cursor.fetchone.return_value = ([{"Plan": {"Node Type": "Seq Scan"}}],)

            result = validate_sql(
                "SELECT title FROM title LIMIT 5;"
            )

        self.assertEqual(result["status"], "passed")
        self.assertFalse(result["details"]["execution_performed"])

    def test_invalid_sql(self):
        result = validate_sql(
            "SELEC title FROM title;"
        )

        self.assertEqual(result["status"], "failed")
        self.assertEqual(
            result["details"]["stage"],
            "sqlglot_parsing",
        )

    def test_create_index_not_executed(self):
        with patch(
            "src.validation.sql_validator.get_connection"
        ) as mock_connection:
            result = validate_sql(
                "CREATE INDEX idx_test_title_year "
                "ON title (production_year);"
            )

        self.assertEqual(result["status"], "passed")
        self.assertFalse(result["details"]["index_created"])
        mock_connection.assert_not_called()

    def test_empty_sql(self):
        result = validate_sql("")

        self.assertEqual(result["status"], "not_applicable")

    def test_multiple_statements_rejected(self):
        result = validate_sql(
            "SELECT 1; SELECT 2;"
        )

        self.assertEqual(result["status"], "failed")


if __name__ == "__main__":
    unittest.main()
