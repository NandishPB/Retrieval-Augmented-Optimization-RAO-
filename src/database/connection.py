
import os

import psycopg
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    """Connect to the PostgreSQL database."""

    required = ["PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD"]

    missing = [key for key in required if not os.getenv(key)]

    if missing:
        raise ValueError(f"Missing database configuration: {missing}")

    return psycopg.connect(
        host=os.getenv("PGHOST"),
        port=os.getenv("PGPORT"),
        dbname=os.getenv("PGDATABASE"),
        user=os.getenv("PGUSER"),
        password=os.getenv("PGPASSWORD")
    )
