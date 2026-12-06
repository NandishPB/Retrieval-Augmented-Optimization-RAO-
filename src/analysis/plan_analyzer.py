
import json

from src.database.connection import get_connection
from src.analysis.sql_parser import parse_sql, get_query_type


# PostgreSQL scan node types
SCAN_NODE_TYPES = {
    "Seq Scan",
    "Index Scan",
    "Index Only Scan",
    "Bitmap Heap Scan",
    "Bitmap Index Scan",
    "Tid Scan",
    "Tid Range Scan",
    "Subquery Scan",
    "Function Scan",
    "Values Scan",
    "CTE Scan",
    "WorkTable Scan",
    "Foreign Scan"
}

# PostgreSQL join algorithms
JOIN_NODE_TYPES = {
    "Nested Loop",
    "Hash Join",
    "Merge Join"
}


def get_query_plan(query: str) -> dict:
    """
    Retrieve PostgreSQL's estimated execution plan.
    Supports SELECT queries only.
    Does not execute the actual query.
    """

    expression = parse_sql(query)

    if get_query_type(expression) != "SELECT":
        raise ValueError(
            "Only SELECT queries are supported currently."
        )

    validated_query = expression.sql(dialect="postgres")

    explain_query = f"EXPLAIN (FORMAT JSON) {validated_query}"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(explain_query)
            result = cur.fetchone()

    plan_data = result[0]

    if isinstance(plan_data, str):
        plan_data = json.loads(plan_data)

    return plan_data[0]


def build_plan_tree(node: dict, depth: int = 0) -> dict:
    """
    Recursively represent PostgreSQL execution-plan nodes.
    """

    plan_node = {
        "node_type": node["Node Type"],
        "depth": depth,
        "startup_cost": node.get("Startup Cost"),
        "total_cost": node.get("Total Cost"),
        "estimated_rows": node.get("Plan Rows"),
        "estimated_width": node.get("Plan Width"),
        "parallel_aware": node.get("Parallel Aware", False),
        "relation_name": node.get("Relation Name"),
        "alias": node.get("Alias"),
        "index_name": node.get("Index Name"),
        "join_type": node.get("Join Type"),
        "children": []
    }

    for child in node.get("Plans", []):
        plan_node["children"].append(
            build_plan_tree(child, depth + 1)
        )

    return plan_node


def collect_plan_nodes(
    plan_tree: dict,
    nodes: list | None = None
) -> list:
    """
    Flatten the recursive plan tree into a node list.
    """

    if nodes is None:
        nodes = []

    nodes.append(plan_tree)

    for child in plan_tree["children"]:
        collect_plan_nodes(child, nodes)

    return nodes


def extract_plan_features(plan_data: dict) -> dict:
    """
    Extract root-level and recursive execution-plan features.
    """

    root_plan = plan_data["Plan"]

    plan_tree = build_plan_tree(root_plan)

    nodes = collect_plan_nodes(plan_tree)

    scan_nodes = [
        node for node in nodes
        if node["node_type"] in SCAN_NODE_TYPES
    ]

    join_nodes = [
        node for node in nodes
        if node["node_type"] in JOIN_NODE_TYPES
    ]

    relations = sorted({
        node["relation_name"]
        for node in nodes
        if node["relation_name"] is not None
    })

    return {
        # Root-level features
        "startup_cost": root_plan["Startup Cost"],
        "total_cost": root_plan["Total Cost"],
        "estimated_rows": root_plan["Plan Rows"],
        "estimated_width": root_plan["Plan Width"],
        "node_type": root_plan["Node Type"],

        # Overall plan features
        "total_node_count": len(nodes),
        "scan_node_count": len(scan_nodes),
        "join_node_count": len(join_nodes),

        "scan_types": sorted({
            node["node_type"] for node in scan_nodes
        }),

        "join_types": sorted({
            node["node_type"] for node in join_nodes
        }),

        "relations_accessed": relations,

        "parallel_aware_node_count": sum(
            node["parallel_aware"] for node in nodes
        ),

        "maximum_plan_depth": max(
            node["depth"] for node in nodes
        ),

        # Complete recursive representation
        "plan_tree": plan_tree
    }
