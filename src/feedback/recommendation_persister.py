
from typing import Any

from psycopg.types.json import Jsonb

from src.agents.contracts import AgentContext, SupervisorResult
from src.database.connection import get_connection


def persist_recommendations(
    context: AgentContext,
    supervisor_result: SupervisorResult,
) -> list[dict[str, Any]]:
    """
    Persist specialist-agent recommendations in the RAO knowledge base.

    Each recommendation is stored with its originating agent so that
    subsequent optimization experiments can be traced to their source.
    """

    if supervisor_result["status"] == "error":
        raise ValueError(
            "Cannot persist recommendations from an errored supervisor result."
        )

    persisted_recommendations = []

    with get_connection() as conn:
        with conn.cursor() as cur:

            # Register or retrieve the query template.
            cur.execute(
                """
                INSERT INTO rao.queries (
                    fingerprint,
                    normalized_query,
                    query_type,
                    structural_features
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (fingerprint)
                DO UPDATE SET
                    last_seen_at = CURRENT_TIMESTAMP
                RETURNING query_id
                """,
                (
                    context["query_fingerprint"],
                    context["normalized_query"],
                    context["query_type"],
                    Jsonb(context["structural_features"]),
                ),
            )

            query_id = cur.fetchone()[0]

            # Persist recommendations from their originating agents.
            for agent_result in supervisor_result["agent_results"]:

                agent_name = agent_result["agent_name"]

                for recommendation in agent_result["recommendations"]:

                    cur.execute(
                        """
                        INSERT INTO rao.optimization_recommendations (
                            query_id,
                            agent_name,
                            recommendation_type,
                            recommendation_data
                        )
                        VALUES (%s, %s, %s, %s)
                        RETURNING recommendation_id
                        """,
                        (
                            query_id,
                            agent_name,
                            recommendation["recommendation_type"],
                            Jsonb(recommendation),
                        ),
                    )

                    recommendation_id = cur.fetchone()[0]

                    persisted_recommendations.append(
                        {
                            "recommendation_id": recommendation_id,
                            "query_id": query_id,
                            "agent_name": agent_name,
                            "recommendation_type": (
                                recommendation["recommendation_type"]
                            ),
                        }
                    )

    return persisted_recommendations
