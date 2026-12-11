from __future__ import annotations

from dataclasses import dataclass
from langmem.reflection import ReflectionExecutor
from langmem import create_memory_store_manager
from langchain_groq import ChatGroq
from langgraph.store.postgres import PostgresStore
from chatup.agents.utils import checkpoint_messages_to_chat, messages_to_groqai_dicts

from chatup.agents.schema import Episode, ProceduralBehaviour, SemanticFact, UserProfile
from chatup.config import Settings
from langchain_core.messages import BaseMessage
from langchain_core.runnables import RunnableConfig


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

@dataclass
class MemoryRuntime:
    settings: Settings
    semantic: ReflectionExecutor
    profile: ReflectionExecutor
    episodic: ReflectionExecutor
    procedural: ReflectionExecutor

    def schedule_background(self, messages: list[BaseMessage], config: RunnableConfig) -> None:
        """Queue a background memory-extraction pass across all four managers."""
        delay = self.settings.background_schedule_interval
        payload = {"messages": messages_to_groqai_dicts(messages)}
        for executor in (self.semantic, self.profile, self.episodic, self.procedural):
            executor.submit(payload, config=config, after_seconds=delay)



def build_memory_runtime(settings: Settings) -> MemoryRuntime:
    """Build a MemoryRuntime: a ReflectionExecutor for semantic memory."""
    # Pass an explicit Groq model instance — langmem's init_chat_model can't
    # infer the provider from a slashed name like "openai/gpt-oss-20b".
    model = ChatGroq(model=settings.memory_model, api_key=settings.groq_api_key)
    # Build the store once and share it across all managers (one DB connection).
    store = build_store(settings)

    semantic_manager = create_memory_store_manager(
        model,
        namespace=("users", "{langgraph_user_id}", "semantic"),
        schemas=[SemanticFact],
        instructions=(
            "Extract durable facts and knowledge from the conversation that are "
            "worth remembering independently of when they were learned."
        ),
        store=store,
    )

    profile_manager = create_memory_store_manager(
        model,
        namespace=("users", "{langgraph_user_id}", "profile"),
        schemas=[UserProfile],
        instructions=(
            "Extract stable attributes of the user's profile: identity, role, "
            "settings, and long-standing preferences."
        ),
        store=store,
    )

    episodic_manager = create_memory_store_manager(
        model,
        namespace=("users", "{langgraph_user_id}", "episodic"),
        schemas=[Episode],
        instructions=(
            "Extract notable past events or interactions: what happened, the "
            "context around it, and the outcome."
        ),
        store=store,
    )

    procedural_manager = create_memory_store_manager(
        model,
        namespace=("users", "{langgraph_user_id}", "procedural"),
        schemas=[ProceduralBehaviour],
        instructions=(
            "Extract how-to knowledge: rules, routines, and steps the assistant "
            "should follow when performing tasks."
        ),
        store=store,
    )
    return MemoryRuntime(
        settings=settings,
        semantic=ReflectionExecutor(semantic_manager, store=store),
        profile=ReflectionExecutor(profile_manager, store=store),
        episodic=ReflectionExecutor(episodic_manager, store=store),
        procedural=ReflectionExecutor(procedural_manager, store=store),
    )

