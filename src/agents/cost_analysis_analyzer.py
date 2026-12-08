
from src.analysis.plan_analyzer import get_query_plan


def collect_plan_nodes(plan_tree):
    nodes = []

    def visit(node):
        nodes.append(node)

        for child in node.get("children", []):
            visit(child)

    visit(plan_tree)
    return nodes


def analyze_cost_distribution(plan_tree):
    nodes = collect_plan_nodes(plan_tree)

    if not nodes:
        return {
            "status": "insufficient_evidence",
            "reason": "Execution plan contains no nodes.",
        }

    total_cost = plan_tree.get("total_cost")

    if total_cost is None:
        return {
            "status": "insufficient_evidence",
            "reason": "Root plan cost is unavailable.",
        }

    expensive_nodes = []

    for node in nodes:
        node_cost = node.get("total_cost")

        if node_cost is None:
            continue

        # Identify nodes whose estimated cost is at least
        # 25% of the root plan's total estimated cost.
        if node_cost >= total_cost * 0.25:
            expensive_nodes.append({
                "node_type": node.get("node_type"),
                "relation_name": node.get("relation_name"),
                "alias": node.get("alias"),
                "estimated_rows": node.get("estimated_rows"),
                "total_cost": node_cost,
                "depth": node.get("depth"),
            })

    expensive_nodes.sort(
        key=lambda node: node["total_cost"],
        reverse=True,
    )

    return {
        "status": "success",
        "root_total_cost": total_cost,
        "total_plan_nodes": len(nodes),
        "expensive_nodes": expensive_nodes,
    }


def analyze_sequential_scans(plan_tree):
    nodes = collect_plan_nodes(plan_tree)

    sequential_scans = []

    for node in nodes:
        if node.get("node_type") == "Seq Scan":
            sequential_scans.append({
                "relation_name": node.get("relation_name"),
                "alias": node.get("alias"),
                "estimated_rows": node.get("estimated_rows"),
                "total_cost": node.get("total_cost"),
                "depth": node.get("depth"),
            })

    return sequential_scans


def analyze_join_operations(plan_tree):
    nodes = collect_plan_nodes(plan_tree)

    join_operations = []

    join_types = {
        "Nested Loop",
        "Hash Join",
        "Merge Join",
    }

    for node in nodes:
        if node.get("node_type") in join_types:
            join_operations.append({
                "node_type": node.get("node_type"),
                "estimated_rows": node.get("estimated_rows"),
                "total_cost": node.get("total_cost"),
                "depth": node.get("depth"),
            })

    return join_operations


def analyze_intermediate_results(plan_tree):
    nodes = collect_plan_nodes(plan_tree)

    results = []

    for node in nodes:
        if node.get("estimated_rows") is None:
            continue

        if node.get("estimated_rows") > 100000:
            results.append({
                "node_type": node.get("node_type"),
                "relation_name": node.get("relation_name"),
                "estimated_rows": node.get("estimated_rows"),
                "total_cost": node.get("total_cost"),
                "depth": node.get("depth"),
            })

    results.sort(
        key=lambda node: node["estimated_rows"],
        reverse=True,
    )

    return results


def analyze_query_cost(plan_tree):
    if not plan_tree:
        return {
            "status": "insufficient_evidence",
            "reason": "No PostgreSQL execution-plan tree was provided.",
        }

    cost_analysis = analyze_cost_distribution(plan_tree)

    if cost_analysis["status"] != "success":
        return cost_analysis

    sequential_scans = analyze_sequential_scans(plan_tree)
    join_operations = analyze_join_operations(plan_tree)
    intermediate_results = analyze_intermediate_results(plan_tree)

    return {
        "status": "success",
        "root_total_cost": cost_analysis["root_total_cost"],
        "total_plan_nodes": cost_analysis["total_plan_nodes"],
        "expensive_nodes": cost_analysis["expensive_nodes"],
        "sequential_scans": sequential_scans,
        "join_operations": join_operations,
        "large_intermediate_results": intermediate_results,
        "analysis_method": "postgresql_estimated_plan_analysis",
        "limitations": [
            "PostgreSQL costs are estimates, not execution times.",
            "Sequential scans are not necessarily inefficient.",
            "Large estimated intermediate results are not automatically problematic.",
            "Actual-versus-estimated row comparisons require EXPLAIN ANALYZE.",
            "The cost thresholds are initial heuristics, not validated decision boundaries.",
        ],
    }
