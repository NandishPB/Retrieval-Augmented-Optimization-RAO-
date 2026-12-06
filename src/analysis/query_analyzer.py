
from src.analysis.sql_parser import (
    parse_sql,
    get_query_type,
    get_tables
)

from src.analysis.query_normalizer import (
    normalize_query,
    generate_query_fingerprint
)

from src.analysis.feature_extractor import extract_features

from src.analysis.plan_analyzer import (
    get_query_plan,
    extract_plan_features
)


def analyze_query(query: str) -> dict:
    """
    Perform complete SQL query analysis for RAO.
    """

    # 1. Parse SQL
    expression = parse_sql(query)

    # 2. Extract basic query information
    query_type = get_query_type(expression)
    tables = get_tables(expression)

    # 3. Normalize query and generate fingerprint
    normalized_query = normalize_query(query)
    fingerprint = generate_query_fingerprint(query)

    # 4. Extract structural features
    structural_features = extract_features(query)

    # 5. Obtain PostgreSQL estimated execution plan
    plan = get_query_plan(query)
    plan_features = extract_plan_features(plan)

    # 6. Combine analysis results
    analysis_result = {
        "query": query,
        "query_type": query_type,
        "tables": tables,
        "normalized_query": normalized_query,
        "fingerprint": fingerprint,
        "structural_features": structural_features,
        "plan_features": plan_features
    }

    return analysis_result
