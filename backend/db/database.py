"""Small synchronous PostgreSQL data-access helpers.

The existing FastAPI routes use these helpers directly. A repository layer will
be introduced in a later Phase 3 mission without changing the public endpoints.
"""

from __future__ import annotations

import psycopg2
from psycopg2.extras import RealDictCursor

from config import settings


def get_db_connection():
    """Create a PostgreSQL connection that returns rows as dictionaries."""

    if not settings.DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is missing. Copy backend/.env.example to backend/.env "
            "and provide the private PostgreSQL connection URL."
        )

    return psycopg2.connect(
        settings.DATABASE_URL,
        cursor_factory=RealDictCursor,
        connect_timeout=max(1, int(settings.READINESS_DATABASE_TIMEOUT_SECONDS)),
        application_name="museum-kiosk-api",
    )


def fetch_one(query: str, params=None):
    """Execute a SELECT query and return one row, or ``None``."""

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params or ())
            return cur.fetchone()
    finally:
        conn.close()


def fetch_all(query: str, params=None):
    """Execute a SELECT query and return all rows."""

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params or ())
            return cur.fetchall()
    finally:
        conn.close()


def execute_query(query: str, params=None) -> None:
    """Execute a write query in a transaction."""

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params or ())
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def execute_returning(query: str, params=None):
    """Execute a write query and return one row from ``RETURNING``."""

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(query, params or ())
            row = cur.fetchone()
        conn.commit()
        return row
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
