
def select_agents_rule_based(
    query_features: dict,
    plan_features: dict
) -> dict:
    """
    Stage 2: Rule-based specialist agent selector.

    Selects one or more specialist agents based on
    structural query and execution-plan features.
    """

    selected_agents = []

    # -----------------------------------------------
    # 1. Join Order Agent
    # -----------------------------------------------

    if query_features["join_condition_count"] >= 2:
        selected_agents.append({
            "agent_name": "join_order_agent",
            "reason": "Query contains multiple join conditions."
        })

    # -----------------------------------------------
    # 2. SQL Rewrite Agent
    # -----------------------------------------------

    if (
        query_features["aggregation_count"] > 0
        or query_features["filter_predicate_count"] > 0
    ):
        selected_agents.append({
            "agent_name": "sql_rewrite_agent",
            "reason": (
                "Query contains aggregation or filter predicates "
                "that may offer rewrite opportunities."
            )
        })

    # -----------------------------------------------
    # 3. Index Recommendation Agent
    # -----------------------------------------------

    if (
        query_features["filter_predicate_count"] > 0
        and plan_features["scan_node_count"] > 0
    ):
        selected_agents.append({
            "agent_name": "index_recommendation_agent",
            "reason": (
                "Query contains filter predicates and "
                "execution-plan scan nodes."
            )
        })

    # -----------------------------------------------
    # 4. Cost Analysis Agent
    # -----------------------------------------------

    if (
        plan_features["total_cost"] > 0
        and plan_features["total_node_count"] > 0
    ):
        selected_agents.append({
            "agent_name": "cost_analysis_agent",
            "reason": (
                "Execution plan contains estimated cost "
                "and plan-node information."
            )
        })

    return {
        "selection_method": "rule_based",
        "selected_agents": selected_agents,
        "selected_agent_count": len(selected_agents)
    }
