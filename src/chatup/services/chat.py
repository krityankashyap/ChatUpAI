from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from psycopg_pool import ConnectionPool

from chatup.config import get_settings
from chatup.services.threads import assert_thread_belongs_to_user

# Short-term memory: process-local chat history, keyed by (user_id, thread_id).
# Lives only while the server runs — it resets on restart and is NOT shared
# across multiple worker processes.
_MEM: dict[tuple[str, str], list] = {}


def chat_once(
    pool: ConnectionPool,
    user_id: str,
    thread_id: str,
    message: str,
) -> tuple[str, str]:
    """Send one user message, get the assistant's reply, and remember both."""
    # Ownership guard: raises if the thread isn't this user's (router -> 404).
    assert_thread_belongs_to_user(pool, user_id, thread_id)

    settings = get_settings()
    key = (user_id, thread_id)  # uniquely identifies this conversation

    # Load this thread's history, or start a new one seeded with the system prompt.
    history = _MEM.setdefault(
        key,
        [SystemMessage(content="You are ChatUp, a helpful assistant.")],
    )

    # Add the new user turn, then send the whole history so the model has context.
    history.append(HumanMessage(content=message))
    model = ChatGroq(model=settings.chat_model, api_key=settings.groq_api_key)
    reply = model.invoke(history).content

    # content may be a plain string or structured (list of parts) — coerce to str.
    if isinstance(reply, str):
        text = reply
    else:
        text = str(reply)

    # Persist the assistant turn so the next call remembers this exchange.
    history.append(AIMessage(content=text))
    return text, thread_id
