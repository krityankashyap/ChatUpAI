from __future__ import annotations

from langgraph.store.postgres import PostgresStore

from chatup.config import Settings


def build_store(settings: Settings) -> PostgresStore:
    """Build a Postgres-backed long-term memory store for the agent.

    Connects to the same database as the rest of the app (via the plain
    libpq DSN — psycopg's ``from_conn_string`` does not accept the
    ``postgresql+psycopg://`` SQLAlchemy URL), runs ``setup()`` to create the
    store tables if they don't exist, and returns the ready-to-use store.
    """
    store_cm = PostgresStore.from_conn_string(settings.postgres_dsn)
    store = store_cm.__enter__()
    store.setup()
    # Keep the context manager alive by binding it to the returned store;
    # otherwise it's garbage-collected and the DB connection closes.
    store._cm = store_cm  # type: ignore[attr-defined]
    return store
