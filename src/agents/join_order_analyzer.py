
from sqlglot import exp, parse_one


JOIN_NODE_TYPES = {
    "Nested Loop",
    "Hash Join",
    "Merge Join",
}


def extract_table_aliases(query: str) -> list[str]:
    """Extract table aliases or table names from a SQL query."""
    expression = parse_one(query, read="postgres")

    aliases = []

    for table in expression.find_all(exp.Table):
        alias = table.alias_or_name

        if alias and alias not in aliases:
            aliases.append(alias)

    return aliases


def extract_join_edges(query: str, aliases: list[str]) -> list[tuple]:
    """
    Extract equality-based relationships between tables.

    Supports both explicit JOIN ... ON and comma-separated
    tables with join predicates in WHERE.
    """
    expression = parse_one(query, read="postgres")
    alias_set = set(aliases)
    edges = set()

    for equality in expression.find_all(exp.EQ):
        left = equality.this
        right = equality.expression

        if not isinstance(left, exp.Column):
            continue

        if not isinstance(right, exp.Column):
            continue

        left_table = left.table
        right_table = right.table

        if (
            left_table in alias_set
            and right_table in alias_set
            and left_table != right_table
        ):
            edges.add(tuple(sorted((left_table, right_table))))

    return sorted(edges)


def is_supported_join_query(query: str) -> tuple[bool, str]:
    """Restrict hint generation to SELECT queries with inner joins."""
    expression = parse_one(query, read="postgres")

    if not isinstance(expression, exp.Select):
        return False, "Only SELECT queries are supported."

    for join in expression.find_all(exp.Join):
        side = (join.args.get("side") or "").upper()
        kind = (join.args.get("kind") or "").upper()

        if side not in ("", "INNER"):
            return False, f"Unsupported join type: {side}."

        if kind not in ("", "INNER"):
            return False, f"Unsupported join kind: {kind}."

    return True, "Supported inner-join query."


def is_join_graph_connected(
    aliases: list[str],
    edges: list[tuple]
) -> bool:
    """Check whether all tables belong to one connected join graph."""
    if len(aliases) <= 1:
        return True

    if not edges:
        return False

    adjacency = {alias: set() for alias in aliases}

    for left, right in edges:
        adjacency[left].add(right)
        adjacency[right].add(left)

    visited = set()
    stack = [aliases[0]]

    while stack:
        current = stack.pop()

        if current in visited:
            continue

        visited.add(current)
        stack.extend(adjacency[current] - visited)

    return len(visited) == len(aliases)


def extract_relation_estimates(plan_tree: dict) -> dict:
    """Extract estimated rows and costs for base relations."""
    relations = {}

    def visit(node):
        relation_name = node.get("relation_name")

        if relation_name:
            alias = node.get("alias") or relation_name

            relations[alias] = {
                "relation_name": relation_name,
                "alias": alias,
                "estimated_rows": node.get("estimated_rows"),
                "total_cost": node.get("total_cost"),
            }

        for child in node.get("children", []):
            visit(child)

    visit(plan_tree)

    return relations


def extract_join_nodes(plan_tree: dict) -> list[dict]:
    """Collect join nodes from the existing recursive plan tree."""
    join_nodes = []

    def visit(node):
        if node.get("node_type") in JOIN_NODE_TYPES:
            join_nodes.append({
                "node_type": node.get("node_type"),
                "depth": node.get("depth"),
                "estimated_rows": node.get("estimated_rows"),
                "total_cost": node.get("total_cost"),
            })

        for child in node.get("children", []):
            visit(child)

    visit(plan_tree)

    return join_nodes


def format_current_join_order(plan_tree: dict) -> str:
    """Represent the existing planned join hierarchy."""
    def build(node):
        node_type = node.get("node_type")

        if node_type in JOIN_NODE_TYPES:
            children = node.get("children", [])

            if len(children) == 2:
                return f"({build(children[0])} ⋈ {build(children[1])})"

        if node.get("relation_name"):
            return node.get("alias") or node.get("relation_name")

        children = node.get("children", [])

        if len(children) == 1:
            return build(children[0])

        if children:
            return "{" + ", ".join(build(child) for child in children) + "}"

        return node_type or "Unknown"

    return build(plan_tree)


def generate_leading_hint(aliases: list[str]) -> str:
    """Generate a left-deep pg_hint_plan Leading hint."""
    if len(aliases) < 2:
        return ""

    tree = f"{aliases[0]} {aliases[1]}"

    for alias in aliases[2:]:
        tree = f"({tree}) {alias}"

    return f"Leading({tree})"

def generate_connected_join_order(relations, edges):
    remaining = set(relations)
    ordered = []

    # Start with the smallest estimated relation.
    first = min(
        remaining,
        key=lambda alias: (relations[alias]["estimated_rows"], alias)
    )

    ordered.append(first)
    remaining.remove(first)

    # Add only relations connected to the existing join group.
    while remaining:
        candidates = [
            alias
            for alias in remaining
            if any(
                frozenset((alias, selected)) in {
                    frozenset(edge) for edge in edges
                }
                for selected in ordered
            )
        ]

        if not candidates:
            return None

        next_alias = min(
            candidates,
            key=lambda alias: (relations[alias]["estimated_rows"], alias)
        )

        ordered.append(next_alias)
        remaining.remove(next_alias)

    return ordered

def analyze_join_order(query: str, plan_tree: dict) -> dict:
    """
    Analyze the existing join order and generate a candidate
    alternative using estimated base-relation cardinalities.
    """
    aliases = extract_table_aliases(query)

    if len(aliases) < 2:
        return {
            "status": "no_op",
            "reason": "Query contains fewer than two tables.",
        }

    supported, reason = is_supported_join_query(query)

    if not supported:
        return {
            "status": "insufficient_evidence",
            "reason": reason,
        }

    edges = extract_join_edges(query, aliases)

    if not is_join_graph_connected(aliases, edges):
        return {
            "status": "insufficient_evidence",
            "reason": (
                "Could not establish a connected join graph "
                "from equality-based join predicates."
            ),
        }

    relations = extract_relation_estimates(plan_tree)

    if set(relations) != set(aliases):
        return {
            "status": "insufficient_evidence",
            "reason": (
                "SQL table aliases do not match the base relations "
                "found in the execution plan."
            ),
            "sql_aliases": aliases,
            "plan_aliases": sorted(relations),
        }

    if any(
        relation["estimated_rows"] is None
        for relation in relations.values()
    ):
        return {
            "status": "insufficient_evidence",
            "reason": "One or more base relations lack estimated row counts.",
        }

    join_nodes = extract_join_nodes(plan_tree)

    if len(join_nodes) != len(aliases) - 1:
        return {
            "status": "insufficient_evidence",
            "reason": "Execution plan does not contain the expected join hierarchy.",
        }

    # Candidate heuristic: join relations in ascending estimated
    # base-relation row count.
    candidate_order = generate_connected_join_order(
    relations,
    edges
    )

    if candidate_order is None:
        return {
        "status": "insufficient_evidence",
        "reason": "Could not generate a connected candidate join order."
    }

    current_order = format_current_join_order(plan_tree)

    candidate_hint = generate_leading_hint(candidate_order)

    return {
        "status": "success",
        "table_aliases": aliases,
        "join_edges": [
            {"left": left, "right": right}
            for left, right in edges
        ],
        "current_join_order": current_order,
        "join_nodes": join_nodes,
        "base_relation_estimates": relations,
        "candidate_join_order": candidate_order,
        "candidate_hint": candidate_hint,
        "hint_type": "Leading",
        "requires_pg_hint_plan": True,
        "analysis_method": "estimated_base_cardinality_heuristic",
        "limitations": [
            "Candidate ordering is heuristic, not proven optimal.",
            "Only equality-connected inner joins are supported.",
            "Estimated rows are used; actual cardinalities are unavailable.",
            "Candidate performance requires experimental validation.",
        ],
    }
