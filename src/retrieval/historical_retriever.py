
from src.analysis.query_normalizer import generate_query_fingerprint
from src.database.connection import get_connection


def retrieve_historical_recommendation(query: str) -> dict:
    """
    Retrieve a previously validated optimization recommendation.

    Retrieval process:
    1. Generate the incoming query fingerprint.
    2. Find the matching historical query template.
    3. Find its optimization recommendations.
    4. Check the latest validation result for each recommendation.
    5. Return the most recent eligible recommendation.

    If no eligible recommendation exists, return a retrieval miss.
    """

    fingerprint = generate_query_fingerprint(query)

    with get_connection() as conn:
        with conn.cursor() as cur:

            # Step 1: Find the historical query template.
            cur.execute(
                """
                SELECT query_id
                FROM rao.queries
                WHERE fingerprint = %s
                """,
                (fingerprint,)
            )

            template = cur.fetchone()

            if template is None:
                return {
                    "match_found": False,
                    "recommendation_found": False,
                    "reason": "No matching historical query template.",
                    "fingerprint": fingerprint
                }

            query_id = template[0]

            # Step 2: Find a recommendation whose latest
            # validation result passes all safety checks.
            cur.execute(
                """
                SELECT
                    r.recommendation_id,
                    r.agent_name,
                    r.recommendation_type,
                    r.recommendation_data,
                    v.sql_valid,
                    v.semantic_equivalence,
                    v.plan_valid,
                    v.regression_detected,
                    v.validation_details,
                    v.validated_at

                FROM rao.optimization_recommendations AS r

                JOIN LATERAL (
                    SELECT
                        sql_valid,
                        semantic_equivalence,
                        plan_valid,
                        regression_detected,
                        validation_details,
                        validated_at

                    FROM rao.validation_results
                    WHERE recommendation_id = r.recommendation_id
                    ORDER BY validated_at DESC NULLS LAST, validation_id DESC
                    LIMIT 1
                ) AS v ON TRUE

                WHERE r.query_id = %s
                  AND v.sql_valid IS TRUE
                  AND v.semantic_equivalence IS TRUE
                  AND v.plan_valid IS TRUE
                  AND v.regression_detected IS FALSE

                ORDER BY r.created_at DESC, r.recommendation_id DESC
                LIMIT 1
                """,
                (query_id,)
            )

            recommendation = cur.fetchone()

            if recommendation is None:
                return {
                    "match_found": True,
                    "recommendation_found": False,
                    "reason": (
                        "Historical query template found, "
                        "but no eligible validated recommendation exists."
                    ),
                    "query_id": query_id,
                    "fingerprint": fingerprint
                }

            return {
                "match_found": True,
                "recommendation_found": True,
                "query_id": query_id,
                "fingerprint": fingerprint,
                "recommendation": {
                    "recommendation_id": recommendation[0],
                    "agent_name": recommendation[1],
                    "recommendation_type": recommendation[2],
                    "recommendation_data": recommendation[3]
                },
                "validation": {
                    "sql_valid": recommendation[4],
                    "semantic_equivalence": recommendation[5],
                    "plan_valid": recommendation[6],
                    "regression_detected": recommendation[7],
                    "validation_details": recommendation[8],
                    "validated_at": recommendation[9]
                }
            }
