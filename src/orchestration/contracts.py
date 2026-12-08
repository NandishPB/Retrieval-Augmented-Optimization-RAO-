from typing import Any, Literal, NotRequired, TypedDict

from src.agents.contracts import SupervisorResult


OrchestrationStatus = Literal["success", "error"]


class NativeExecutionResult(TypedDict):
    columns: list[str]
    rows: list[tuple[Any, ...]]
    row_count: int


class OrchestrationResult(TypedDict):
    status: OrchestrationStatus
    query: str

    selected_path: NotRequired[Literal[1, 2, 3]]
    routing_reason: NotRequired[str]
    requires_optimization: NotRequired[bool]

    # Path 1: Native PostgreSQL execution
    native_execution: NotRequired[NativeExecutionResult]

    # Path 2: Historical retrieval
    retrieval_result: NotRequired[dict[str, Any]]

    # Path 3: Specialist agent execution
    agent_selection: NotRequired[dict[str, Any]]
    supervisor_result: NotRequired[SupervisorResult]

    # Error information
    error: NotRequired[str]