
from src.analysis.feature_extractor import extract_features
from src.analysis.plan_analyzer import (
    get_query_plan,
    extract_plan_features
)

from src.retrieval.historical_retriever import (
    retrieve_historical_recommendation
)

from src.router.agent_selector import select_agents_rule_based


def is_simple_query(features: dict) -> bool:
    """
    Identify straightforward single-table SELECT queries.
    """

    return (
        features["query_type"] == "SELECT"
        and features["table_count"] == 1
        and features["join_condition_count"] == 0
        and features["subquery_count"] == 0
        and features["aggregation_count"] == 0
        and not features["has_group_by"]
    )


def route_query(query: str) -> dict:
    """
    Stage 1: Rule-based main router.

    Path 1: Native PostgreSQL
    Path 2: Historical recommendation retrieval
    Path 3: Specialist agent selection

    Stage 2 is invoked only for Path 3.
    """

    # Extract structural query features.
    features = extract_features(query)

    # --------------------------------------------------
    # Path 1: Simple queries bypass optimization.
    # --------------------------------------------------

    if is_simple_query(features):
        return {
            "selected_path": 1,
            "routing_reason": (
                "Simple single-table query. "
                "No joins, subqueries, or grouping required."
            ),
            "query_features": features,
            "requires_optimization": False
        }

    # --------------------------------------------------
    # Path 2: Search historical recommendations.
    # --------------------------------------------------

    retrieval_result = retrieve_historical_recommendation(query)

    if retrieval_result["recommendation_found"]:
        return {
            "selected_path": 2,
            "routing_reason": (
                "A matching historical query with an "
                "eligible validated optimization recommendation "
                "was found."
            ),
            "query_features": features,
            "requires_optimization": False,
            "retrieval_result": retrieval_result
        }

    # --------------------------------------------------
    # Path 3: Retrieve plan features and invoke Stage 2.
    # --------------------------------------------------

    plan = get_query_plan(query)
    plan_features = extract_plan_features(plan)

    agent_selection = select_agents_rule_based(
        features,
        plan_features
    )

    return {
        "selected_path": 3,
        "routing_reason": (
            "No eligible historical optimization recommendation "
            "was found. Route to specialist agents."
        ),
        "query_features": features,
        "plan_features": plan_features,
        "requires_optimization": True,
        "retrieval_result": retrieval_result,
        "agent_selection": agent_selection
    }
