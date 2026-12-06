from __future__ import annotations

from langchain.agents import create_agent
from langchain_groq import ChatGroq
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph.state import CompiledStateGraph

from chatup.config import Settings


def build_agent(settings: Settings, checkpointer: PostgresSaver) -> CompiledStateGraph:
    """Build a LangGraph agent whose state is persisted in Postgres."""
    # Pass an explicit Groq model instance — create_agent can't infer the
    # provider from a slashed name like "openai/gpt-oss-120b".
    model = ChatGroq(model=settings.chat_model, api_key=settings.groq_api_key)
    return create_agent(
        model,                     # the LLM the agent runs on
        tools=[],                  # no tools yet — plain chat agent
        checkpointer=checkpointer, # persists per-thread state to Postgres
    ).with_config({"recursion_limit": 50})  # cap graph steps to avoid runaway loops