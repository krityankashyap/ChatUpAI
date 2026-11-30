from __future__ import annotations

from psycopg_pool import ConnectionPool

from chatup.repositories import list_threads as list_threads_repo


def list_user_threads(pool: ConnectionPool, user_id: str) -> list[dict]:
    """Return all threads belonging to the given user, newest first."""
    return list_threads_repo(pool, user_id)
