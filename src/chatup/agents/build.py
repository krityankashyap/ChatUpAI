from __future__ import annotations

from dataclasses import dataclass

from langchain.agents import create_agent
from langchain.agents.middleware import dynamic_prompt
from langchain_groq import ChatGroq
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.store.postgres import PostgresStore

from chatup.config import Settings

_BASE_PROMPT = "You are ChatUp, a helpful assistant with long-term memory."


@dataclass
class AgentContext:
    """Per-invocation context passed to the agent.

    ``memory_prompt`` holds the caller-retrieved long-term memories, injected
    into the system prompt so the agent can recall them across threads.
    """

    memory_prompt: str = ""


@dynamic_prompt
def _inject_memories(request) -> str:
    """Build the system prompt, appending any retrieved long-term memories."""
    ctx = request.runtime.context
    memory = getattr(ctx, "memory_prompt", "") if ctx else ""
    if memory:
        return f"{_BASE_PROMPT}\n\n{memory}"
    return _BASE_PROMPT


def build_agent(
    settings: Settings,
    checkpointer: PostgresSaver,
    store: PostgresStore | None = None,
) -> CompiledStateGraph:
    """Build a LangGraph agent whose state is persisted in Postgres."""
    # Pass an explicit Groq model instance — create_agent can't infer the
    # provider from a slashed name like "openai/gpt-oss-120b".
    model = ChatGroq(model=settings.chat_model, api_key=settings.groq_api_key)
    return create_agent(
        model,                     # the LLM the agent runs on
        # No inline memory tools — long-term memory is retrieved by the caller
        # and injected via the dynamic prompt (avoids the Groq tool-call schema
        # mismatch on structured `content`). Background extraction is handled by
        # the reflection managers (MemoryRuntime).
        tools=[],
        middleware=[_inject_memories],
        context_schema=AgentContext,
        checkpointer=checkpointer, # persists per-thread state to Postgres
        store=store,               # long-term memory store (cross-thread)
    ).with_config({"recursion_limit": 50})  # cap graph steps to avoid runaway loops
