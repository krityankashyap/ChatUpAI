from __future__ import annotations

from langchain.agents import create_agent
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph.state import CompiledStateGraph

from chatup.config import Settings


def build_agent(settings: Settings, checkpointer: PostgresSaver) -> CompiledStateGraph:
    """Build a LangGraph agent whose state is persisted in Postgres."""
    return create_agent(
        settings.chat_model,       # which LLM the agent runs on
        tools=[],                  # no tools yet — plain chat agent
        checkpointer=checkpointer, # persists per-thread state to Postgres
    ).with_config({"recursion_limit": 50})  # cap graph steps to avoid runaway loops