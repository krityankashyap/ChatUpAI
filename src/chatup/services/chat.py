from __future__ import annotations

from psycopg_pool import ConnectionPool

from chatup.agents.runtime import AppRuntime
from chatup.repositories import touch_thread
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


def get_thread_compaction(
    pool: ConnectionPool,
    runtime: AppRuntime,
    user_id: str,
    thread_id: str,
) -> dict:
    """Return the thread's latest auto-compaction summary (after an ownership check)."""
    # Ownership guard: raises if the thread isn't this user's (router -> 404).
    assert_thread_belongs_to_user(pool, user_id, thread_id)

    summary = runtime.get_compaction_summary(user_id, thread_id)
    return {
        "thread_id": thread_id,
        "has_compaction": summary is not None,
        "summary": summary,
    }


def compact_thread_history(
    pool: ConnectionPool,
    runtime: AppRuntime,
    user_id: str,
    thread_id: str,
) -> dict:
    """Manually compact a thread's history (after an ownership check).

    Bumps the thread's ``updated_at`` only when something was actually compacted.
    """
    # Ownership guard: raises if the thread isn't this user's (router -> 404).
    assert_thread_belongs_to_user(pool, user_id, thread_id)

    result = runtime.compact_thread(user_id, thread_id)
    if result["compacted"]:
        touch_thread(pool, thread_id)
    return result
