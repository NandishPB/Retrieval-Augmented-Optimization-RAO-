
from typing import Any, Literal, NotRequired, TypedDict

from src.agents.contracts import Recommendation


# ---------------------------------------------------------
# Execution status definitions
# ---------------------------------------------------------

ExecutionStatus = Literal[
    "eligible",
    "not_executable",
    "running",
    "completed",
    "failed",
    "rolled_back"
]


# ---------------------------------------------------------
# Optimization decision definitions
# ---------------------------------------------------------

OptimizationDecision = Literal[
    "accepted",
    "rejected",
    "inconclusive",
    "not_applicable"
]


# ---------------------------------------------------------
# Execution measurements
# ---------------------------------------------------------

class ExecutionMeasurement(TypedDict):
    planning_time_ms: float
    execution_time_ms: float
    total_time_ms: float
    execution_success: bool


# ---------------------------------------------------------
# Execution plan information
# ---------------------------------------------------------

class ExecutionPlan(TypedDict):
    plan_before: NotRequired[dict[str, Any]]
    plan_after: NotRequired[dict[str, Any]]


# ---------------------------------------------------------
# Execution result
# ---------------------------------------------------------

class ExecutionResult(TypedDict):
    status: ExecutionStatus
    decision: OptimizationDecision

    recommendation: Recommendation

    baseline_measurements: list[ExecutionMeasurement]
    optimized_measurements: list[ExecutionMeasurement]

    baseline_plan: NotRequired[dict[str, Any]]
    optimized_plan: NotRequired[dict[str, Any]]

    performance_summary: NotRequired[dict[str, Any]]
    validation_summary: NotRequired[dict[str, Any]]

    rollback_performed: bool
    error: NotRequired[str]
