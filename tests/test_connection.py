
from src.database.connection import get_connection


def test_connection():
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT
                        current_database(),
                        current_user,
                        version();
                """)

                result = cur.fetchone()

                print("Database connection successful!")
                print("Database:", result[0])
                print("User:", result[1])
                print("PostgreSQL:", result[2])

    except Exception as error:
        print("Database connection failed!")
        print(error)


if __name__ == "__main__":
    test_connection()
