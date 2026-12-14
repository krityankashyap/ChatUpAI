from __future__ import annotations

import uuid

from psycopg_pool import ConnectionPool

from chatup.repositories import delete_thread as delete_thread_repo
from chatup.repositories import ensure_thread
from chatup.repositories import ensure_user
from chatup.repositories import list_threads as list_threads_repo
from chatup.repositories import thread_belongs_to_user, update_thread_title


def assert_thread_belongs_to_user(
    pool: ConnectionPool, user_id: str, thread_id: str
) -> None:
    """Raise if the thread does not exist or isn't owned by the user."""
    if not thread_belongs_to_user(pool, user_id, thread_id):
        raise ValueError("Thread not found for user.")


def list_user_threads(pool: ConnectionPool, user_id: str) -> list[dict]:
    """Return all threads belonging to the given user, newest first."""
    return list_threads_repo(pool, user_id)


def create_thread(pool: ConnectionPool, user_id: str, title: str) -> dict:
    """Create a new thread for the user with a freshly generated id."""
    ensure_user(pool, user_id)
    title = title.strip() or "New Thread"
    thread_id = str(f"{user_id}:{uuid.uuid4()}")
    return ensure_thread(pool, user_id, thread_id, title=title)


def rename_thread(
    pool: ConnectionPool, user_id: str, thread_id: str, title: str
) -> dict | None:
    """Rename a thread the user owns. Returns None if no such thread exists."""
    return update_thread_title(pool, user_id, thread_id, title)


def delete_thread(pool: ConnectionPool, runtime, user_id: str, thread_id: str) -> bool:
    """Delete a user's thread and its persisted chat history.

    Returns True if the thread existed and was removed, False otherwise.
    """
    deleted = delete_thread_repo(pool, user_id, thread_id)
    if deleted:
        # Also drop the thread's checkpointer state (chat history).
        try:
            runtime.checkpointer.delete_thread(thread_id)
        except Exception:
            # History cleanup is best-effort; the thread row is already gone.
            pass
    return deleted
