import unittest
from unittest.mock import patch

from src.execution.index_executor import (
    parse_index_candidate,
    inspect_index_candidate,
)


class TestIndexCandidateParser(unittest.TestCase):

    def test_valid_single_column_index(self):
        sql = (
            'CREATE INDEX ON "public"."title" '
            '("production_year");'
        )

        result = parse_index_candidate(sql)

        self.assertEqual(
            result,
            {
                "schema_name": "public",
                "table_name": "title",
                "column_name": "production_year",
            },
        )

    def test_multi_column_index_rejected(self):
        sql = (
            'CREATE INDEX ON "public"."title" '
            '("production_year", "id");'
        )

        self.assertIsNone(parse_index_candidate(sql))

    def test_unqualified_table_rejected(self):
        sql = "CREATE INDEX ON title (production_year);"

        self.assertIsNone(parse_index_candidate(sql))

    def test_wrong_schema_rejected_by_inspector(self):
        sql = (
            'CREATE INDEX ON "other_schema"."title" '
            '("production_year");'
        )

        result = inspect_index_candidate(sql)

        self.assertEqual(result["status"], "rejected")
        self.assertFalse(result["eligible"])


class TestIndexCandidateInspection(unittest.TestCase):

    @patch("src.execution.index_executor.get_connection")
    @patch("src.execution.index_executor.validate_sql")
    def test_existing_table_and_column_without_covering_index(
        self,
        mock_validate,
        mock_connection,
    ):
        mock_validate.return_value = {
            "status": "passed",
            "summary": "SQL validation passed",
            "details": {},
        }

        mock_cursor = mock_connection.return_value.cursor.return_value.__enter__.return_value

        mock_cursor.fetchone.side_effect = [
            ("r",),                   # Table exists
            ("production_year",),     # Column exists
        ]

        mock_cursor.fetchall.return_value = []

        sql = (
            'CREATE INDEX ON "public"."title" '
            '("production_year");'
        )

        result = inspect_index_candidate(sql)

        self.assertEqual(result["status"], "safe")
        self.assertTrue(result["eligible"])
        self.assertEqual(result["target"]["table_name"], "title")

        mock_connection.return_value.close.assert_called_once()

    @patch("src.execution.index_executor.get_connection")
    @patch("src.execution.index_executor.validate_sql")
    def test_missing_table_rejected(
        self,
        mock_validate,
        mock_connection,
    ):
        mock_validate.return_value = {
            "status": "passed",
            "summary": "SQL validation passed",
            "details": {},
        }

        mock_cursor = mock_connection.return_value.cursor.return_value.__enter__.return_value
        mock_cursor.fetchone.return_value = None

        sql = (
            'CREATE INDEX ON "public"."unknown_table" '
            '("some_column");'
        )

        result = inspect_index_candidate(sql)

        self.assertEqual(result["status"], "rejected")
        self.assertFalse(result["eligible"])
        self.assertEqual(result["reason"], "Target table does not exist.")

    @patch("src.execution.index_executor.get_connection")
    @patch("src.execution.index_executor.validate_sql")
    def test_existing_covering_index_rejected(
        self,
        mock_validate,
        mock_connection,
    ):
        mock_validate.return_value = {
            "status": "passed",
            "summary": "SQL validation passed",
            "details": {},
        }

        mock_cursor = mock_connection.return_value.cursor.return_value.__enter__.return_value

        mock_cursor.fetchone.side_effect = [
            ("r",),
            ("production_year",),
        ]

        mock_cursor.fetchall.return_value = [
            (
                "idx_title_year",
                "btree",
                "production_year",
                False,
                True,
                True,
                1,
            )
        ]

        sql = (
            'CREATE INDEX ON "public"."title" '
            '("production_year");'
        )

        result = inspect_index_candidate(sql)

        self.assertEqual(result["status"], "rejected")
        self.assertFalse(result["eligible"])
        self.assertEqual(len(result["covering_indexes"]), 1)


if __name__ == "__main__":
    unittest.main()