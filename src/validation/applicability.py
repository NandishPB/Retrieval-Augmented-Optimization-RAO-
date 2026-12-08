from typing import Any


VALIDATION_RULES: dict[str, dict[str, bool]] = {
    "join_order_hint": {
        "sql": True,
        "semantic": True,
        "plan": True,
        "performance": True,
    },
    "sql_rewrite": {
        "sql": True,
        "semantic": True,
        "plan": True,
        "performance": True,
    },
    "index_creation": {
        "sql": True,
        "semantic": False,
        "plan": True,
        "performance": True,
    },
    "execution_plan_investigation": {
        "sql": False,
        "semantic": False,
        "plan": False,
        "performance": False,
    },

    "select_star": {
        "sql": False,
        "semantic": False,
        "plan": False,
        "performance": False,
    },
    "repeated_predicate": {
        "sql": False,
        "semantic": False,
        "plan": False,
        "performance": False,
    },
    "subquery_structure": {
        "sql": False,
        "semantic": False,
        "plan": False,
        "performance": False,
    },
}


def get_validation_applicability(
    recommendation_type: str,
) -> dict[str, bool]:
    """
    Return the validation checks applicable to a recommendation type.

    Unknown recommendation types are not assumed to be executable.
    """
    rules = VALIDATION_RULES.get(recommendation_type)

    if rules is None:
        return {
            "sql": False,
            "semantic": False,
            "plan": False,
            "performance": False,
        }

    return rules.copy()