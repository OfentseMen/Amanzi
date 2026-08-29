import os

import psycopg2
import psycopg2.extras

DB_DSN = (
    f"host={os.environ.get('DB_HOST', 'localhost')} "
    f"port={os.environ.get('DB_PORT', '5432')} "
    f"dbname={os.environ.get('DB_NAME', 'amanzix')} "
    f"user={os.environ.get('DB_USER', 'amanzix')} "
    f"password={os.environ.get('DB_PASSWORD', 'amanzix')}"
)


def get_connection():
    conn = psycopg2.connect(DB_DSN)
    conn.autocommit = True
    return conn


def query(sql, params=None):
    """Runs a read query and returns a list of dicts."""
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params or ())
            return [dict(row) for row in cur.fetchall()]
