from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from contextlib import AbstractContextManager

from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.store.postgres import PostgresStore

from chatup.agents.build import build_agent
from chatup.agents.memory_runtime import build_store
from chatup.agents.utils import checkpoint_messages_to_chat
from chatup.config import Settings


def extract_assistant_reply(messages: list[BaseMessage]) -> str:
    """Return the text of the most recent assistant message, or ''."""
    for message in reversed(messages):
        if isinstance(message, AIMessage):
            content = message.content
            return content if isinstance(content, str) else str(content)
    return ""


@dataclass
class AppRuntime:
    """Holds the runtime state of the ChatUp application."""
    settings: Settings
    checkpointer: PostgresSaver
    agent: CompiledStateGraph
    store: PostgresStore | None = None
    # Keeps the checkpointer's connection context manager alive for the app's
    # lifetime — otherwise it's GC'd and the DB connection closes.
    _checkpointer_cm: AbstractContextManager[PostgresSaver] = field(default=None, repr=False)

    @classmethod
    def create_app_runtime(cls, settings: Settings) -> AppRuntime:
        """Build an AppRuntime: open a Postgres checkpointer, store, and agent."""
        # from_conn_string needs the plain libpq DSN, not the SQLAlchemy URL.
        checkpointer_cm = PostgresSaver.from_conn_string(settings.postgres_dsn)
        checkpointer = checkpointer_cm.__enter__()
        checkpointer.setup()
        store = build_store(settings)  # long-term memory store (cross-thread)
        agent = build_agent(settings, checkpointer, store)
        return cls(
            settings=settings,
            checkpointer=checkpointer,
            agent=agent,
            store=store,
            _checkpointer_cm=checkpointer_cm,
        )

    def close(self) -> None:
        """Release the checkpointer's and store's database connections."""
        if self._checkpointer_cm is not None:
            self._checkpointer_cm.__exit__(None, None, None)
            self._checkpointer_cm = None
        store_cm = getattr(self.store, "_cm", None)
        if store_cm is not None:
            store_cm.__exit__(None, None, None)
            self.store._cm = None  # type: ignore[attr-defined]

    def chat(self, user_id: str, thread_id: str, user_message: str) -> tuple[str, list[BaseMessage]]:
        config = self._chat_config(user_id, thread_id)
        self.agent.invoke(
            {"messages": [{"role": "user", "content": user_message}]},
            config=config,
        )
        snapshot = self.agent.get_state(config)
        messages = (snapshot.values or {}).get("messages") or []
        return extract_assistant_reply(messages), messages

    def get_chat_history(self, user_id: str, thread_id: str) -> list[dict[str, str]]:
        """Return this thread's persisted conversation as chat-friendly dicts."""
        config = self._chat_config(user_id, thread_id)
        snapshot = self.agent.get_state(config)
        messages = (snapshot.values or {}).get("messages") or []
        return checkpoint_messages_to_chat(messages)

    def _chat_config(self, user_id: str, thread_id: str) -> RunnableConfig:
        return {
            "configurable": {
                "thread_id": thread_id,
                "langgraph_user_id": user_id,
                "user_id": user_id,
            },
        }


def create_app_runtime(settings: Settings) -> AppRuntime:
    """Module-level entry point; delegates to AppRuntime.create_app_runtime."""
    return AppRuntime.create_app_runtime(settings)
