from __future__ import annotations

from psycopg_pool import ConnectionPool

from chatup.agents.runtime import AppRuntime
from chatup.services.threads import assert_thread_belongs_to_user


def chat_once(
    pool: ConnectionPool,
    runtime: AppRuntime,
    user_id: str,
    thread_id: str,
    message: str,
) -> tuple[str, str]:
    """Send one user message through the agent and return (reply, thread_id).

    History/short-term memory is persisted per thread by the agent's
    PostgresSaver checkpointer, keyed by ``thread_id`` in the run config.
    """
    # Ownership guard: raises if the thread isn't this user's (router -> 404).
    assert_thread_belongs_to_user(pool, user_id, thread_id)

    reply, _ = runtime.chat(user_id, thread_id, message)
    return reply, thread_id


def stream_chat_once(
    pool: ConnectionPool,
    runtime: AppRuntime,
    user_id: str,
    thread_id: str,
    message: str,
):
    """Ownership-checked generator of chat-stream events for one turn."""
    # Ownership guard: raises if the thread isn't this user's (router -> 404).
    assert_thread_belongs_to_user(pool, user_id, thread_id)
    return runtime.stream_chat(user_id, thread_id, message)


def get_thread_message_list(
    pool: ConnectionPool,
    runtime: AppRuntime,
    user_id: str,
    thread_id: str,
) -> list[dict[str, str]]:
    """Return a thread's persisted chat history (after an ownership check)."""
    # Ownership guard: raises if the thread isn't this user's (router -> 404).
    assert_thread_belongs_to_user(pool, user_id, thread_id)

    return runtime.get_chat_history(user_id, thread_id)
