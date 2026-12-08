
import unittest

from src.validation.performance_validator import validate_performance


class TestPerformanceValidator(unittest.TestCase):

    def setUp(self):
        self.baseline = [
            {
                "execution_time_ms": 100.0,
                "planning_time_ms": 10.0,
            }
            for _ in range(5)
        ]

    def test_significant_improvement(self):
        optimized = [
            {
                "execution_time_ms": 80.0,
                "planning_time_ms": 8.0,
            }
            for _ in range(5)
        ]

        result = validate_performance(
            self.baseline,
            optimized,
        )

        self.assertEqual(result["status"], "passed")
        self.assertLess(
            result["details"]["percentage_change"]["total_time"],
            -5.0,
        )

    def test_significant_regression(self):
        optimized = [
            {
                "execution_time_ms": 120.0,
                "planning_time_ms": 10.0,
            }
            for _ in range(5)
        ]

        result = validate_performance(
            self.baseline,
            optimized,
        )

        self.assertEqual(result["status"], "failed")
        self.assertTrue(
            result["details"]["regression_detected"]
        )

    def test_insufficient_measurements(self):
        optimized = [
            {
                "execution_time_ms": 80.0,
                "planning_time_ms": 8.0,
            }
            for _ in range(2)
        ]

        result = validate_performance(
            self.baseline,
            optimized,
        )

        self.assertEqual(result["status"], "inconclusive")

    def test_negligible_improvement(self):
        optimized = [
            {
                "execution_time_ms": 98.0,
                "planning_time_ms": 10.0,
            }
            for _ in range(5)
        ]

        result = validate_performance(
            self.baseline,
            optimized,
        )

        self.assertEqual(result["status"], "inconclusive")

    def test_invalid_measurements_are_ignored(self):
        optimized = [
            {
                "execution_time_ms": 80.0,
                "planning_time_ms": 8.0,
            }
            for _ in range(3)
        ]

        optimized.extend([
            {"execution_time_ms": -1, "planning_time_ms": 5},
            {"execution_time_ms": 80},
        ])

        result = validate_performance(
            self.baseline,
            optimized,
        )

        self.assertEqual(result["status"], "passed")
        self.assertEqual(
            result["details"]["optimized_runs"],
            3,
        )


if __name__ == "__main__":
    unittest.main()
