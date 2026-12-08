
from typing import Any

from src.validation.performance_validator import validate_performance


def evaluate_index_experiment(
    baseline_measurements: list[dict[str, Any]],
    optimized_measurements: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Evaluate an index experiment against baseline measurements.

    Uses the existing performance validator and its acceptance
    criteria. Index creation overhead remains separately reported.
    """

    return validate_performance(
        baseline_measurements=baseline_measurements,
        optimized_measurements=optimized_measurements,
    )
