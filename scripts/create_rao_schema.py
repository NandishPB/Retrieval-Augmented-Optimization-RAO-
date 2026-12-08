
from pathlib import Path

from src.database.connection import get_connection


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SCHEMA_FILE = PROJECT_ROOT / "src" / "database" / "rao_schema.sql"


def create_rao_schema():

    if not SCHEMA_FILE.exists():
        raise FileNotFoundError(
            f"Schema file not found: {SCHEMA_FILE}"
        )

    sql = SCHEMA_FILE.read_text(encoding="utf-8")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)

    print("RAO Knowledge Base schema created successfully.")


if __name__ == "__main__":
    create_rao_schema()
