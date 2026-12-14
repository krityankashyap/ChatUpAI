from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any
from contextlib import AbstractContextManager

from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    RemoveMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.store.postgres import PostgresStore

from chatup.agents.build import AgentContext, build_agent, build_summarization_middleware
from chatup.agents.e2b_tools import kill_sandboxes
from chatup.agents.execution_decision import decide_execution
from chatup.agents.memory_runtime import MemoryRuntime, build_memory_runtime, build_store
from chatup.agents.utils import (
    _content,
    checkpoint_messages_to_chat,
    extract_compaction_summary,
    is_summarization_message,
)
from chatup.config import Settings


# Public memory-type names -> the store namespace segment they map to.
_MEMORY_TYPE_TO_NAMESPACE = {
    "semantic": "semantic",
    "episodic": "episodic",
    "profile": "profile",
    "user_profile": "profile",
    "procedural": "procedural",
}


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
    memory: MemoryRuntime | None = None
    # Per-thread E2B sandbox ids, shared with the sandbox tools so they reconnect
    # to (or create) one sandbox per thread. Killed on shutdown.
    sandbox_ids: dict[str, str] = field(default_factory=dict, repr=False)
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
        # Shared thread->sandbox id map: the sandbox tools populate it and the
        # runtime kills those sandboxes on shutdown.
        sandbox_ids: dict[str, str] = {}
        agent = build_agent(settings, checkpointer, store, sandbox_ids)
        memory = build_memory_runtime(settings)  # background memory managers
        return cls(
            settings=settings,
            checkpointer=checkpointer,
            agent=agent,
            store=store,
            memory=memory,
            sandbox_ids=sandbox_ids,
            _checkpointer_cm=checkpointer_cm,
        )

    def close(self) -> None:
        """Release the checkpointer's and store's database connections."""
        # Kill any live per-thread sandboxes before dropping DB connections.
        kill_sandboxes(self.settings, self.sandbox_ids)
        if self._checkpointer_cm is not None:
            self._checkpointer_cm.__exit__(None, None, None)
            self._checkpointer_cm = None
        store_cm = getattr(self.store, "_cm", None)
        if store_cm is not None:
            store_cm.__exit__(None, None, None)
            self.store._cm = None  # type: ignore[attr-defined]

    def chat(self, user_id: str, thread_id: str, user_message: str) -> tuple[str, list[BaseMessage]]:
        config = self.prepare_turn(user_id, thread_id, user_message)
        self.agent.invoke(
            {"messages": [{"role": "user", "content": user_message}]},
            config=config,
            context=AgentContext(memory_prompt=self._build_memory_prompt(user_id)),
        )
        snapshot = self.agent.get_state(config)
        messages = (snapshot.values or {}).get("messages") or []
        if self.memory is not None:
            self.memory.schedule_background(messages, config)
        return extract_assistant_reply(messages), messages

    def _build_memory_prompt(self, user_id: str) -> str:
        """Render the user's stored long-term memories as prompt context."""
        if self.store is None:
            return ""
        grouped = self.list_memories(user_id)
        sections = [
            ("User profile", "user_profile"),
            ("Known facts", "semantic"),
            ("Past episodes", "episodic"),
            ("Behaviour rules", "procedural"),
        ]
        lines: list[str] = []
        for label, key in sections:
            items = grouped.get(key) or []
            if not items:
                continue
            lines.append(f"{label}:")
            for item in items:
                value = item.value
                content = value.get("content", value) if isinstance(value, dict) else value
                lines.append(f"- {content}")
        if not lines:
            return ""
        return (
            "Known information about the user from past conversations "
            "(use it to answer, do not say you lack this info):\n" + "\n".join(lines)
        )

    @staticmethod
    def _args_summary(args: Any) -> str:
        if args is None:
            return ""
        if isinstance(args, str):
            return args
        try:
            return json.dumps(args, ensure_ascii=False)
        except TypeError:
            return str(args)

    def stream_chat(self, user_id: str, thread_id: str, user_message: str):
        """Yield SSE-style events for one chat turn.

        Streams assistant tokens as they are generated and, alongside them,
        surfaces sandbox tool calls/results and auto-compaction so the UI can
        show what the agent is doing. Then persists history, schedules
        background memory, and emits the complete reply.
        """
        config = self.prepare_turn(user_id, thread_id, user_message)
        yield {"type": "start"}
        status = self._e2b_status_event(config)
        if status is not None:
            yield status
        yield {"type": "status", "message": "Thinking"}

        started_tokens = False
        prior = (self.agent.get_state(config).values or {}).get("messages") or []
        message_count = len(prior) + 1
        # Stream tokens ("messages") and graph state updates ("updates") together:
        # tokens drive the live reply; updates expose tool calls and compaction.
        for mode, data in self.agent.stream(
            {"messages": [{"role": "user", "content": user_message}]},
            config=config,
            context=AgentContext(memory_prompt=self._build_memory_prompt(user_id)),
            stream_mode=["messages", "updates"],
        ):
            if mode == "messages":
                message = data[0] if isinstance(data, tuple) else data
                if not isinstance(message, AIMessageChunk):
                    continue
                content = message.content
                text = content if isinstance(content, str) else str(content)
                if not text:
                    continue
                if not started_tokens:
                    started_tokens = True
                    yield {"type": "token_start"}
                yield {"type": "token", "content": text}
                continue

            if mode != "updates" or not isinstance(data, dict):
                continue
            for update in data.values():
                messages = (update or {}).get("messages") or []
                if not isinstance(messages, list):
                    messages = [messages]
                kept = [m for m in messages if not isinstance(m, RemoveMessage)]
                # A RemoveMessage paired with a summary message = auto-compaction.
                if any(isinstance(m, RemoveMessage) for m in messages) and any(
                    is_summarization_message(m) for m in kept
                ):
                    summary = extract_compaction_summary(kept) or ""
                    yield {
                        "type": "compaction",
                        "trigger": "auto",
                        "messages_before": message_count,
                        "messages_after": len(kept),
                        "summary_preview": summary[:240] or None,
                    }
                    message_count = len(kept)
                    continue

                message_count += len(kept)
                for message in kept:
                    if isinstance(message, AIMessage):
                        for call in message.tool_calls or []:
                            yield {
                                "type": "tool_call",
                                "name": call.get("name") or "",
                                "args_summary": self._args_summary(call.get("args")),
                            }
                    elif isinstance(message, ToolMessage):
                        yield {
                            "type": "tool_result",
                            "name": message.name or "",
                            "preview": _content(message),
                        }

        snapshot = self.agent.get_state(config)
        messages = (snapshot.values or {}).get("messages") or []
        if self.memory is not None:
            self.memory.schedule_background(messages, config)
        yield {
            "type": "done",
            "reply": extract_assistant_reply(messages),
            "thread_id": thread_id,
        }

    def get_chat_history(self, user_id: str, thread_id: str) -> list[dict[str, str]]:
        """Return this thread's persisted conversation as chat-friendly dicts."""
        config = self._chat_config(user_id, thread_id)
        snapshot = self.agent.get_state(config)
        messages = (snapshot.values or {}).get("messages") or []
        return checkpoint_messages_to_chat(messages)

    def get_compaction_summary(self, user_id: str, thread_id: str) -> str | None:
        """Return the latest auto-compaction summary for this thread, if any."""
        config = self._chat_config(user_id, thread_id)
        snapshot = self.agent.get_state(config)
        messages = (snapshot.values or {}).get("messages") or []
        return extract_compaction_summary(messages)

    def compact_thread(self, user_id: str, thread_id: str) -> dict:
        """Manually compact a thread's history using the summarization middleware.

        Runs the same ``SummarizationMiddleware`` the agent uses automatically,
        but in manual mode (triggers as soon as there's more than ``keep``
        messages), then writes the summarized state back to the checkpointer.
        Returns a result dict matching the ``CompactThreadResult`` schema.
        """
        config = self._chat_config(user_id, thread_id)
        snapshot = self.agent.get_state(config)
        messages = (snapshot.values or {}).get("messages") or []
        messages_before = len(messages)

        middleware = build_summarization_middleware(self.settings, manual=True)
        # before_model only reads state["messages"]; runtime is unused here.
        update = middleware.before_model({"messages": messages}, runtime=None)
        if update is None:
            return {
                "thread_id": thread_id,
                "compacted": False,
                "trigger": "manual",
                "messages_before": messages_before,
                "messages_after": messages_before,
                "summary_preview": "",
                "summary": "",
                "detail": "Nothing to compact yet.",
            }

        self.agent.update_state(config, update)
        after = (self.agent.get_state(config).values or {}).get("messages") or []
        summary = extract_compaction_summary(after) or ""
        return {
            "thread_id": thread_id,
            "compacted": True,
            "trigger": "manual",
            "messages_before": messages_before,
            "messages_after": len(after),
            "summary_preview": summary[:240],
            "summary": summary,
            "detail": "",
        }

    def list_memories(self, user_id: str, limit: int = 100) -> dict[str, list]:
        """Return this user's long-term memories grouped by type.

        Searches the store under each per-user namespace and returns a dict
        keyed by memory type, each holding up to ``limit`` store search results.
        """
        if self.store is None:
            return {"semantic": [], "procedural": [], "episodic": [], "user_profile": []}
        return {
            "semantic": self.store.search(("users", user_id, "semantic"), limit=limit),
            "procedural": self.store.search(("users", user_id, "procedural"), limit=limit),
            "episodic": self.store.search(("users", user_id, "episodic"), limit=limit),
            "user_profile": self.store.search(("users", user_id, "profile"), limit=limit),
        }

    def list_memories_by_type(
        self, user_id: str, memory_type: str, limit: int = 100
    ) -> list[dict]:
        """Return one memory type's stored contents for a user.

        Returns an empty list if there is no store or ``memory_type`` is unknown.
        """
        namespace_key = _MEMORY_TYPE_TO_NAMESPACE.get(memory_type)
        if self.store is None or namespace_key is None:
            return []
        items = self.store.search(("users", user_id, namespace_key), limit=limit)
        return [item.dict() for item in items]

    def schedule_memory_update(
        self, user_id: str, thread_id: str, messages: list[BaseMessage]
    ) -> None:
        """Queue a background long-term-memory extraction for this conversation."""
        if self.memory is None:
            return
        config = self._chat_config(user_id, thread_id)
        self.memory.schedule_background(messages, config)

    def prepare_turn(self, user_id: str, thread_id: str, user_message: str) -> RunnableConfig:
        """Build the run config, adding an execution-routing decision when E2B is on.

        With sandboxes enabled, classify whether this turn should run code (and in
        which language) and stash the choice in the config so
        ``ExecutionRouteMiddleware`` can expose or hide the sandbox tools.
        """
        config = self._chat_config(user_id, thread_id)
        if not self.settings.e2b_api_key:
            return config
        prior = (self.agent.get_state(config).values or {}).get("messages") or []
        decision = decide_execution(self.settings, prior, user_message)
        config["configurable"]["execution_decision"] = decision.choice
        config["configurable"]["source_language"] = decision.source_language
        return config

    @staticmethod
    def _e2b_status_event(config: RunnableConfig) -> dict | None:
        """Build a stream status event describing the sandbox routing decision."""
        configurable = config.get("configurable") or {}
        decision = configurable.get("execution_decision")
        if decision == "execute":
            language = configurable.get("source_language") or "code"
            return {"type": "e2b_status", "enabled": True, "message": f"Sandbox execution ({language})"}
        if decision == "answer":
            return {"type": "e2b_status", "enabled": False, "message": "No sandbox"}
        return None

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
