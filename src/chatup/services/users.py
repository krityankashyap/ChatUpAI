from __future__ import annotations

from psycopg_pool import ConnectionPool

from chatup.repositories import ensure_thread, ensure_user

def login_user(
    pool: ConnectionPool,
    user_id: str,
    display_name: str | None = None,
) -> dict:
    """
    Ensure the user exists in the database and return the user record.
    """
    # Create the user if it doesn't exist
    user = ensure_user(pool, user_id, display_name)
    # For the user create a default thread 
    thread_id = f"{user_id}-default-thread"
    # Create the default thread if it doesn't exist
    ensure_thread(pool, user_id, thread_id, title="Main chat")

    return user

