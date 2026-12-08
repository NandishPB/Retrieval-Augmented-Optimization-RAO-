
from typing import Any

from src.agents.contracts import Recommendation
from src.execution.execution_controller import (
    assess_execution_eligibility,
)
from src.execution.performance_evaluator import (
    evaluate_index_experiment,
)
from src.execution.transactional_index_experiment import (
    run_transactional_index_experiment,
)


def execute_recommendation(
    recommendation: Recommendation,
    original_query: str,
    baseline_measurements: list[dict[str, Any]],
    repetitions: int = 3,
) -> dict[str, Any]:
    """
    Coordinate a controlled index optimization experiment.

    The experimental index is always rolled back.
    This function does not persist optimization decisions.
    """

    # Step 1: Preflight eligibility
    eligibility = assess_execution_eligibility(recommendation)

    if not eligibility["eligible"]:
        return {
            "status": "not_executable",
            "decision": "not_applicable",
            "eligibility": eligibility,
            "rollback_performed": False,
        }

    # Step 2: Run transactional experiment
    experiment = run_transactional_index_experiment(
        candidate_sql=eligibility["candidate_sql"],
        original_query=original_query,
        repetitions=repetitions,
    )

    if experiment["status"] != "completed":
        return {
            "status": experiment["status"],
            "decision": "inconclusive",
            "eligibility": eligibility,
            "experiment": experiment,
            "rollback_performed": experiment.get(
                "rollback_performed", False
            ),
        }

    # Step 3: Verify rollback
    if not experiment["rollback_performed"]:
        return {
            "status": "failed",
            "decision": "inconclusive",
            "eligibility": eligibility,
            "experiment": experiment,
            "rollback_performed": False,
            "error": "Experimental rollback was not confirmed.",
        }

    # Step 4: Evaluate performance
    validation = evaluate_index_experiment(
        baseline_measurements=baseline_measurements,
        optimized_measurements=experiment["measurements"],
    )

    validation_status = validation["status"]

    if validation_status == "passed":
        decision = "accepted"
    elif validation_status == "failed":
        decision = "rejected"
    else:
        decision = "inconclusive"

    return {
        "status": "completed",
        "decision": decision,
        "eligibility": eligibility,
        "experiment": experiment,
        "performance_validation": validation,
        "rollback_performed": True,
        "index_persisted": False,
    }
