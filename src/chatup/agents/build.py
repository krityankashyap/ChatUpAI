from __future__ import annotations

from dataclasses import dataclass

from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware, dynamic_prompt
from langchain_groq import ChatGroq
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.store.postgres import PostgresStore

from chatup.agents.e2b_tools import build_e2b_tools
from chatup.agents.execution_decision import ExecutionRouteMiddleware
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


def build_summarization_middleware(
    settings: Settings,
    *,
    manual: bool = False,
) -> SummarizationMiddleware:
    """Build the compaction middleware that summarizes long threads.

    Auto mode triggers on the configured message/token thresholds. Manual mode
    triggers as soon as the thread exceeds ``keep`` messages, so an explicit
    "compact now" request always has something to collapse. Either way we keep
    the most recent ``compaction_keep_messages`` messages live after summarizing.
    """
    keep = settings.compaction_keep_messages
    if manual:
        trigger: tuple | list = ("messages", keep + 1)
    else:
        trigger = [
            ("messages", settings.compaction_trigger_messages),
            ("tokens", settings.compaction_trigger_tokens),
        ]
    # Explicit Groq model instance — create_agent/middleware can't infer the
    # provider from a bare model name the way the OpenAI default would.
    summarizer = ChatGroq(model=settings.effective_summarization_model, api_key=settings.groq_api_key)
    return SummarizationMiddleware(
        summarizer,
        trigger=trigger,
        keep=("messages", keep),
    )


def build_agent(
    settings: Settings,
    checkpointer: PostgresSaver,
    store: PostgresStore | None = None,
    sandbox_ids: dict[str, str] | None = None,
) -> CompiledStateGraph:
    """Build a LangGraph agent whose state is persisted in Postgres."""
    # Pass an explicit Groq model instance — create_agent can't infer the
    # provider from a slashed name like "openai/gpt-oss-120b".
    model = ChatGroq(model=settings.chat_model, api_key=settings.groq_api_key)
    # No inline memory tools — long-term memory is retrieved by the caller and
    # injected via the dynamic prompt (avoids the Groq tool-call schema mismatch
    # on structured `content`). Background extraction is handled by the
    # reflection managers (MemoryRuntime).
    tools: list = []
    middleware = [_inject_memories]
    if settings.e2b_api_key:
        # Sandbox code-execution tools, exposed to the model only on turns the
        # execution router decides need code (ExecutionRouteMiddleware).
        tools.extend(build_e2b_tools(settings, sandbox_ids if sandbox_ids is not None else {}))
        middleware.append(ExecutionRouteMiddleware())
    if settings.compaction_auto_enabled:
        # Auto-compact long threads before the next model turn.
        middleware.append(build_summarization_middleware(settings))
    return create_agent(
        model,                     # the LLM the agent runs on
        tools=tools,
        middleware=middleware,
        context_schema=AgentContext,
        checkpointer=checkpointer, # persists per-thread state to Postgres
        store=store,               # long-term memory store (cross-thread)
    ).with_config({"recursion_limit": 50})  # cap graph steps to avoid runaway loops
