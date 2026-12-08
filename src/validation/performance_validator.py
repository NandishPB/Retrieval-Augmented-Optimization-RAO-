
from statistics import median
from typing import Any

from src.validation.contracts import ValidationCheck


MIN_REPETITIONS = 3
SIGNIFICANCE_THRESHOLD = 0.05


def _result(
    status: str,
    summary: str,
    details: dict[str, Any],
) -> ValidationCheck:
    return {
        "status": status,
        "summary": summary,
        "details": details,
    }


def _extract_measurements(
    measurements: list[dict[str, Any]],
) -> list[dict[str, float]]:
    """Extract valid execution and planning measurements."""

    valid = []

    for measurement in measurements:
        try:
            execution_time = float(
                measurement["execution_time_ms"]
            )
            planning_time = float(
                measurement["planning_time_ms"]
            )

            if (
                execution_time < 0
                or planning_time < 0
            ):
                continue

            valid.append({
                "execution_time_ms": execution_time,
                "planning_time_ms": planning_time,
            })

        except (KeyError, TypeError, ValueError):
            continue

    return valid


def _percentage_change(
    baseline: float,
    optimized: float,
) -> float | None:
    """Positive means slower; negative means faster."""

    if baseline == 0:
        return None

    return ((optimized - baseline) / baseline) * 100


def validate_performance(
    baseline_measurements: list[dict[str, Any]],
    optimized_measurements: list[dict[str, Any]],
) -> ValidationCheck:
    """
    Compare repeated baseline and optimized measurements.

    Uses medians to reduce the influence of individual timing outliers.

    A performance improvement is accepted only when combined
    planning + execution time improves by more than 5%, without
    an execution-time regression greater than 5%.
    """

    baseline = _extract_measurements(
        baseline_measurements
    )
    optimized = _extract_measurements(
        optimized_measurements
    )

    # Require enough valid measurements on both sides.
    if (
        len(baseline) < MIN_REPETITIONS
        or len(optimized) < MIN_REPETITIONS
    ):
        return _result(
            "inconclusive",
            "Insufficient valid measurements for performance comparison.",
            {
                "minimum_repetitions": MIN_REPETITIONS,
                "baseline_valid_runs": len(baseline),
                "optimized_valid_runs": len(optimized),
            },
        )

    # Calculate median execution and planning times.
    baseline_execution = median(
        item["execution_time_ms"] for item in baseline
    )
    optimized_execution = median(
        item["execution_time_ms"] for item in optimized
    )

    baseline_planning = median(
        item["planning_time_ms"] for item in baseline
    )
    optimized_planning = median(
        item["planning_time_ms"] for item in optimized
    )

    baseline_total = baseline_execution + baseline_planning
    optimized_total = optimized_execution + optimized_planning

    execution_change = _percentage_change(
        baseline_execution,
        optimized_execution,
    )

    planning_change = _percentage_change(
        baseline_planning,
        optimized_planning,
    )

    total_change = _percentage_change(
        baseline_total,
        optimized_total,
    )

    # A regression is significant when execution or combined
    # planning + execution time becomes more than 5% slower.
    execution_regression = (
        execution_change is not None
        and execution_change > SIGNIFICANCE_THRESHOLD * 100
    )

    total_regression = (
        total_change is not None
        and total_change > SIGNIFICANCE_THRESHOLD * 100
    )

    regression_detected = (
        execution_regression or total_regression
    )

    details = {
        "baseline_runs": len(baseline),
        "optimized_runs": len(optimized),
        "minimum_repetitions": MIN_REPETITIONS,
        "comparison_method": "median",
        "significance_threshold_percent": (
            SIGNIFICANCE_THRESHOLD * 100
        ),
        "baseline": {
            "execution_time_ms": baseline_execution,
            "planning_time_ms": baseline_planning,
            "total_time_ms": baseline_total,
        },
        "optimized": {
            "execution_time_ms": optimized_execution,
            "planning_time_ms": optimized_planning,
            "total_time_ms": optimized_total,
        },
        "percentage_change": {
            "execution_time": execution_change,
            "planning_time": planning_change,
            "total_time": total_change,
        },
        "execution_regression": execution_regression,
        "total_time_regression": total_regression,
        "regression_detected": regression_detected,
    }

    if regression_detected:
        return _result(
            "failed",
            "The optimized query shows a significant performance regression.",
            details,
        )

    # Do not claim success if the combined improvement is
    # too small to exceed the significance threshold.
    if (
        total_change is None
        or total_change >= -SIGNIFICANCE_THRESHOLD * 100
    ):
        return _result(
            "inconclusive",
            "No significant combined performance improvement was demonstrated.",
            details,
        )

    if execution_change is None:
        return _result(
            "inconclusive",
            "Execution-time improvement could not be established because the baseline execution time is zero.",
            details,
        )

    return _result(
        "passed",
        "A significant combined planning and execution time improvement was demonstrated without significant execution regression.",
        details,
    )
