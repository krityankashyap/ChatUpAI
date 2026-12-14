from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import BaseMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.config import get_config
from pydantic import BaseModel, Field

from chatup.agents.e2b_tools import E2B_TOOL_NAMES
from chatup.agents.utils import messages_to_groqai_dicts
from chatup.config import Settings

ExecutionChoice = Literal["execute", "answer"]
SourceLanguage = Literal["python", "javascript", "cpp", "other"]

# Groq has no OpenAI-style Decisions API, so we route each turn with a small
# structured-output classification call on the chat model instead.
_DECISION_SYSTEM = """You route a chat turn for an assistant that has a code sandbox.
Classify the latest user message on two axes and return only the structured fields.

needs_execution:
- "execute": answering correctly needs writing and running code — a calculation, parsing,
  data processing, running a program, predicting what a snippet prints or returns, or a
  follow-up that depends on code already run in this thread.
- "answer": conversation, opinion, or something memory already covers; no computed result needed.

source_language (the language of code in the latest message, labelled as given, never translated):
- "python" — Python, or a calculation that needs code but has no source snippet.
- "javascript" — JavaScript.
- "cpp" — C or C++ (iostream, cout, cin, #include, int main).
- "other" — another language, or there is no code to run."""

_LANGUAGE_NOTES = {
    "python": 'The source language is Python. Run that code with run_code and language "python". Do not translate it.',
    "javascript": 'The source language is JavaScript. Run that code with run_code and language "javascript". Do not translate it into Python.',
    "cpp": (
        "The source language is C++. Write the user's snippet to a .cpp file unchanged, "
        "compile it with g++, and run the binary. If g++ is missing, install it, then compile. "
        "Do not rewrite the snippet as Python or JavaScript."
    ),
    "other": (
        "Run the user's code in the language it is written in, using write_file and run_command. "
        "Do not rewrite it as Python."
    ),
}

_EXECUTE_PREFIX = "This turn was routed to sandbox execution."


class _DecisionSchema(BaseModel):
    """Structured output the routing model fills in."""

    needs_execution: ExecutionChoice = Field(
        ..., description="Whether this turn should run code in the sandbox."
    )
    source_language: SourceLanguage = Field(
        ..., description="Language of the code in the latest message (python if none)."
    )


@dataclass(frozen=True)
class ExecutionDecision:
    choice: ExecutionChoice
    source_language: SourceLanguage


def _decision_messages(prior: list[BaseMessage], user_message: str) -> list[dict[str, str]]:
    """Build the classifier input: system rubric, prior turns, latest user message."""
    items: list[dict[str, str]] = [{"role": "system", "content": _DECISION_SYSTEM}]
    for item in messages_to_groqai_dicts(prior):
        role = item.get("role")
        content = str(item.get("content") or "").strip()
        # Keep only real conversation turns; the rubric above is the only system message.
        if role in {"user", "assistant"} and content:
            items.append({"role": role, "content": content})
    items.append({"role": "user", "content": user_message})
    return items


def decide_execution(
    settings: Settings,
    prior: list[BaseMessage],
    user_message: str,
    *,
    model: Any | None = None,
) -> ExecutionDecision:
    """Classify whether this turn should run code, and in which source language.

    Uses a temperature-0 structured-output call on the Groq chat model. Any
    failure falls back to ``answer``/``python`` so routing never breaks a turn.
    """
    llm = model or ChatGroq(
        model=settings.chat_model,
        api_key=settings.groq_api_key,
        temperature=0,
    )
    try:
        result = llm.with_structured_output(_DecisionSchema).invoke(
            _decision_messages(prior, user_message)
        )
        return ExecutionDecision(
            choice=result.needs_execution,
            source_language=result.source_language,
        )
    except Exception:
        # Routing is best-effort: on any failure, answer without the sandbox.
        return ExecutionDecision(choice="answer", source_language="python")


def _tool_name(tool: Any) -> str:
    if isinstance(tool, dict):
        return str(tool.get("name") or "")
    return str(getattr(tool, "name", ""))


def _system_text(system_message: SystemMessage | None) -> str:
    if system_message is None:
        return ""
    content = system_message.content
    if isinstance(content, str):
        return content
    return str(content)


def _execute_note(source_language: str | None) -> str:
    language_note = _LANGUAGE_NOTES.get(source_language or "", _LANGUAGE_NOTES["other"])
    return (
        f"{_EXECUTE_PREFIX} Compute the result with the sandbox tools and base the reply on their output.\n"
        f"{language_note}\n"
        "If a run fails, read the error and run a fixed version in the same language in the same sandbox.\n"
        "The reply must include the value that came back from the tool.\n"
        "Memory language preferences still control code samples shown to the user. "
        "Execution must use the source language above."
    )


def apply_execution_route(request: Any, decision: str | None, source_language: str | None = None) -> Any:
    """Keep sandbox tools (and add an execute note) only on an ``execute`` turn."""
    if decision == "execute":
        text = _system_text(request.system_message)
        if _EXECUTE_PREFIX in text:
            return request
        combined = f"{text}\n\n{_execute_note(source_language)}".strip()
        return request.override(system_message=SystemMessage(content=combined))
    # answer (or no decision): strip the sandbox tools from the model request.
    tools = [tool for tool in request.tools if _tool_name(tool) not in E2B_TOOL_NAMES]
    return request.override(tools=tools)


class ExecutionRouteMiddleware(AgentMiddleware):
    """Expose sandbox tools to the model only after a decision of ``execute``."""

    def _routed(self, request):
        configurable = get_config().get("configurable") or {}
        return apply_execution_route(
            request,
            configurable.get("execution_decision"),
            configurable.get("source_language"),
        )

    def wrap_model_call(self, request, handler):
        return handler(self._routed(request))

    async def awrap_model_call(self, request, handler):
        return await handler(self._routed(request))
