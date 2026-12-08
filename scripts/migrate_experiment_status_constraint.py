
from src.database.connection import get_connection


def migrate():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                ALTER TABLE rao.optimization_experiments
                DROP CONSTRAINT optimization_experiments_execution_status_check;
            """)

            cur.execute("""
                ALTER TABLE rao.optimization_experiments
                ADD CONSTRAINT optimization_experiments_execution_status_check
                CHECK (
                    execution_status IN (
                        'eligible',
                        'not_executable',
                        'running',
                        'completed',
                        'failed',
                        'rolled_back'
                    )
                );
            """)

    print("Execution status constraint updated successfully.")


if __name__ == "__main__":
    migrate()
