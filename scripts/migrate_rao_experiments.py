
from src.database.connection import get_connection


def migrate():
    statements = [
        # -------------------------------------------------
        # 1. Create optimization experiments table
        # -------------------------------------------------
        """
        CREATE TABLE IF NOT EXISTS rao.optimization_experiments (
            experiment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

            recommendation_id BIGINT NOT NULL
                REFERENCES rao.optimization_recommendations(recommendation_id)
                ON DELETE CASCADE,

            query_id BIGINT NOT NULL
                REFERENCES rao.queries(query_id)
                ON DELETE CASCADE,

            instance_id BIGINT
                REFERENCES rao.query_instances(instance_id)
                ON DELETE SET NULL,

            experiment_type VARCHAR(100) NOT NULL,

            execution_status VARCHAR(30) NOT NULL
                CHECK (
                    execution_status IN (
                        'running',
                        'completed',
                        'failed',
                        'rejected',
                        'inconclusive',
                        'not_executable'
                    )
                ),

            decision VARCHAR(30) NOT NULL DEFAULT 'inconclusive'
                CHECK (
                    decision IN (
                        'accepted',
                        'rejected',
                        'inconclusive',
                        'not_applicable'
                    )
                ),

            rollback_performed BOOLEAN,

            index_creation_time_ms DOUBLE PRECISION,

            baseline_summary JSONB,

            optimized_summary JSONB,

            validation_summary JSONB,

            error_message TEXT,

            started_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

            completed_at TIMESTAMPTZ
        )
        """,

        # -------------------------------------------------
        # 2. Add experiment_id to execution plans
        # -------------------------------------------------
        """
        ALTER TABLE rao.execution_plans
        ADD COLUMN IF NOT EXISTS experiment_id BIGINT
            REFERENCES rao.optimization_experiments(experiment_id)
            ON DELETE SET NULL
        """,

        # -------------------------------------------------
        # 3. Add experiment_id to execution measurements
        # -------------------------------------------------
        """
        ALTER TABLE rao.execution_measurements
        ADD COLUMN IF NOT EXISTS experiment_id BIGINT
            REFERENCES rao.optimization_experiments(experiment_id)
            ON DELETE SET NULL
        """,

        # -------------------------------------------------
        # 4. Replace existing unique indexes
        # -------------------------------------------------
        """
        DROP INDEX IF EXISTS rao.uq_rao_plans_instance_type
        """,

        """
        DROP INDEX IF EXISTS rao.uq_rao_measurements_instance_run
        """,

        # Baseline plans
        """
        CREATE UNIQUE INDEX uq_rao_plans_instance_type
        ON rao.execution_plans(instance_id, plan_type)
        WHERE instance_id IS NOT NULL
          AND experiment_id IS NULL
        """,

        # Experiment plans
        """
        CREATE UNIQUE INDEX uq_rao_plans_experiment_type
        ON rao.execution_plans(experiment_id, plan_type)
        WHERE experiment_id IS NOT NULL
        """,

        # Baseline measurements
        """
        CREATE UNIQUE INDEX uq_rao_measurements_instance_run
        ON rao.execution_measurements(
            instance_id,
            execution_mode,
            run_number
        )
        WHERE instance_id IS NOT NULL
          AND execution_mode IS NOT NULL
          AND run_number IS NOT NULL
          AND experiment_id IS NULL
        """,

        # Experiment measurements
        """
        CREATE UNIQUE INDEX uq_rao_measurements_experiment_run
        ON rao.execution_measurements(
            experiment_id,
            execution_mode,
            run_number
        )
        WHERE experiment_id IS NOT NULL
          AND execution_mode IS NOT NULL
          AND run_number IS NOT NULL
        """,

        # -------------------------------------------------
        # 5. Create lookup indexes
        # -------------------------------------------------
        """
        CREATE INDEX IF NOT EXISTS idx_rao_experiments_recommendation
        ON rao.optimization_experiments(recommendation_id)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_rao_experiments_query
        ON rao.optimization_experiments(query_id)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_rao_experiments_instance
        ON rao.optimization_experiments(instance_id)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_rao_plans_experiment
        ON rao.execution_plans(experiment_id)
        """,

        """
        CREATE INDEX IF NOT EXISTS idx_rao_measurements_experiment
        ON rao.execution_measurements(experiment_id)
        """,
    ]

    print("Starting RAO experiment schema migration...")

    # The connection context commits on success and rolls back
    # automatically if any statement raises an exception.
    with get_connection() as conn:
        with conn.cursor() as cur:
            for number, statement in enumerate(statements, start=1):
                cur.execute(statement)
                print(f"Step {number}/{len(statements)} completed.")

    print("\nRAO experiment schema migration completed successfully.")


if __name__ == "__main__":
    migrate()
