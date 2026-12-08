
from typing import Any, Literal, NotRequired, TypedDict


# ---------------------------------------------------------
# Agent status definitions
# ---------------------------------------------------------

AgentStatus = Literal[
    "success",
    "no_op",
    "insufficient_evidence",
    "error"
]


# ---------------------------------------------------------
# Evidence structure
# ---------------------------------------------------------

class EvidenceItem(TypedDict):
    evidence_id: str
    source: str
    description: str
    observed_value: NotRequired[Any]
    location: NotRequired[str]


# ---------------------------------------------------------
# Finding structure
# ---------------------------------------------------------

class Finding(TypedDict):
    finding_type: str
    description: str
    severity: NotRequired[Literal["low", "medium", "high"]]
    evidence_refs: list[str]


# ---------------------------------------------------------
# Recommendation structure
# ---------------------------------------------------------

class Recommendation(TypedDict):
    recommendation_type: str
    description: str
    proposed_change: dict[str, Any]
    expected_benefit: str
    potential_risks: list[str]
    evidence_refs: list[str]
    validation_requirements: list[str]


# ---------------------------------------------------------
# Common input provided to specialist agents
# ---------------------------------------------------------

class AgentContext(TypedDict):
    # Query information
    raw_query: str
    normalized_query: str
    query_fingerprint: str
    query_type: str

    # Structural analysis
    structural_features: dict[str, Any]

    # PostgreSQL execution-plan analysis
    plan_features: dict[str, Any]

    # Optional additional context
    plan_tree: NotRequired[dict[str, Any]]
    database_metadata: NotRequired[dict[str, Any]]
    historical_context: NotRequired[dict[str, Any]]


# ---------------------------------------------------------
# Common output returned by specialist agents
# ---------------------------------------------------------

class AgentResult(TypedDict):
    agent_name: str
    status: AgentStatus
    analysis_summary: str
    findings: list[Finding]
    recommendations: list[Recommendation]
    evidence: list[EvidenceItem]
    risks: list[str]
    assumptions: list[str]
    requires_validation: bool

class SupervisorResult(TypedDict):
    status: Literal[
        "success",
        "partial_success",
        "no_recommendations",
        "error"
    ]
    analysis_summary: str
    agent_results: list[AgentResult]
    findings: list[Finding]
    recommendations: list[Recommendation]
    evidence: list[EvidenceItem]
    conflicts: list[str]
    risks: list[str]
    assumptions: list[str]
    requires_validation: bool