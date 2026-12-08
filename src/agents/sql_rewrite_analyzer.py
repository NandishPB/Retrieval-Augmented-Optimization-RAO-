
from sqlglot import exp, parse_one


def analyze_select_star(expression):
    findings = []

    for select in expression.find_all(exp.Select):
        for projection in select.expressions:
            if isinstance(projection, exp.Star):
                findings.append({
                    "finding_type": "select_star",
                    "description": (
                        "SELECT * retrieves all columns. "
                        "Selecting only required columns may reduce "
                        "data transfer and unnecessary column processing."
                    ),
                    "severity": "low",
                })

    return findings


def analyze_repeated_predicates(expression):
    findings = []

    for where_clause in expression.find_all(exp.Where):
        seen = set()

        for predicate in where_clause.this.flatten():
            if isinstance(predicate, (exp.And, exp.Or)):
                continue

            normalized = predicate.sql(dialect="postgres")

            if normalized in seen:
                findings.append({
                    "finding_type": "repeated_predicate",
                    "description": (
                        f"Repeated predicate detected: {normalized}"
                    ),
                    "severity": "low",
                })
            else:
                seen.add(normalized)

    return findings


def analyze_query_structure(expression):
    findings = []

    subqueries = list(expression.find_all(exp.Subquery))

    if subqueries:
        findings.append({
            "finding_type": "subquery_structure",
            "description": (
                f"Query contains {len(subqueries)} subquery expression(s). "
                "Review whether their execution structure can be improved."
            ),
            "severity": "low",
        })

    return findings


def analyze_sql_rewrite(query):
    expression = parse_one(query, read="postgres")

    if not isinstance(expression, exp.Select):
        return {
            "status": "no_op",
            "reason": "Only SELECT queries are supported.",
            "findings": [],
        }

    findings = []

    findings.extend(analyze_select_star(expression))
    findings.extend(analyze_repeated_predicates(expression))
    findings.extend(analyze_query_structure(expression))

    if not findings:
        return {
            "status": "no_op",
            "reason": "No supported rewrite opportunities were identified.",
            "findings": [],
        }

    return {
        "status": "success",
        "findings": findings,
        "analysis_method": "conservative_sql_pattern_analysis",
        "limitations": [
            "Detected patterns are optimization opportunities, not proof of inefficiency.",
            "No automatic SQL transformation is performed.",
            "Semantic equivalence must be established before accepting a rewrite.",
            "Actual performance must be experimentally validated.",
        ],
    }
