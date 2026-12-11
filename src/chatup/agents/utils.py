from __future__ import annotations

import json

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)


def _content(message: BaseMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts)
    return str(content)


def extract_assistant_reply(messages: list[BaseMessage]) -> str:
    """Last non-empty assistant text (skips tool-call-only turns)."""
    for message in reversed(messages):
        if not isinstance(message, AIMessage):
            continue
        text = _content(message).strip()
        if text:
            return text
    return ""


def checkpoint_messages_to_chat(messages: list[BaseMessage]) -> list[dict[str, str]]:
    """Convert a list of checkpoint messages to a chat-friendly format."""
    chat_messages: list[dict[str, str]]= []

    for message in messages:
        if isinstance(message, AIMessage):
            role = "assistant"
        else:
            role = "user"
        content = _content(message)
        chat_messages.append({"role": role, "content": content})

    return chat_messages


def messages_to_groqai_dicts(messages: list[BaseMessage]) -> list[dict]:
    """Convert LangChain messages to Groq/OpenAI-compatible chat dicts.

    Each message is mapped by its class to the matching chat role:
    SystemMessage -> "system", HumanMessage -> "user", AIMessage ->
    "assistant" (with any tool calls), ToolMessage -> "tool". Text content is
    normalized via ``_content``.
    """
    groq_messages: list[dict] = []

    for message in messages:
        if isinstance(message, SystemMessage):
            groq_messages.append({"role": "system", "content": _content(message)})
        elif isinstance(message, HumanMessage):
            groq_messages.append({"role": "user", "content": _content(message)})
        elif isinstance(message, AIMessage):
            entry: dict = {"role": "assistant", "content": _content(message)}
            groq_messages.append(entry)
        elif isinstance(message, ToolMessage):
            groq_messages.append(
                {
                    "role": "tool",
                    "content": _content(message),
                    "tool_call_id": message.tool_call_id,
                }
            )

    return groq_messages