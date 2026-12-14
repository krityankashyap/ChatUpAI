from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from chatup.api.deps import PoolDependency, RuntimeDependency, UserIdDependency
from chatup.repositories import touch_thread
from chatup.schema.api import (
    ChatRequest,
    ChatResponse,
    CompactionSummaryResponse,
    CompactThreadResult,
    MessageItem,
    MessageResponse,
)
from chatup.services.chat import (
    chat_once,
    compact_thread_history,
    get_thread_compaction,
    get_thread_message_list,
    stream_chat_once,
)

router = APIRouter(prefix="/api/threads", tags=["threads"])


@router.get("/{thread_id}/messages", response_model=MessageResponse)
def list_messages(
    thread_id: str,
    pool: PoolDependency,
    runtime: RuntimeDependency,
    user_id: UserIdDependency,
) -> MessageResponse:
    try:
        # Reads persisted history; also enforces thread ownership.
        history = get_thread_message_list(pool, runtime, user_id, thread_id)
    except ValueError as exc:
        # Ownership/not-found failures -> 404.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    messages = [MessageItem(role=m["role"], content=m["content"]) for m in history]
    return MessageResponse(thread_id=thread_id, messages=messages)


@router.get("/{thread_id}/compaction", response_model=CompactionSummaryResponse)
def get_thread_compaction_summary(
    thread_id: str,
    pool: PoolDependency,
    runtime: RuntimeDependency,
    user_id: UserIdDependency,
) -> CompactionSummaryResponse:
    try:
        # Reads the latest compaction summary; also enforces thread ownership.
        result = get_thread_compaction(pool, runtime, user_id, thread_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    return CompactionSummaryResponse(**result)


@router.post("/{thread_id}/compact", response_model=CompactThreadResult)
def compact_thread(
    thread_id: str,
    pool: PoolDependency,
    runtime: RuntimeDependency,
    user_id: UserIdDependency,
) -> CompactThreadResult:
    try:
        # Runs the summarization middleware manually; also enforces ownership.
        result = compact_thread_history(pool, runtime, user_id, thread_id)
    except HTTPException:
        raise  # already an HTTP error — pass it through untouched
    except ValueError as exc:
        # Ownership/not-found failures -> 404.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except Exception as exc:
        # Anything else (e.g. the summarizer call failing) -> 500.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
        ) from exc
    return CompactThreadResult(**result)


@router.post("/{thread_id}/chat", response_model=ChatResponse)
def chat_in_thread(
    thread_id: str,
    body: ChatRequest,
    pool: PoolDependency,
    runtime: RuntimeDependency,  # shared agent runtime (PostgresSaver-backed)
    user_id: UserIdDependency,  # resolved from the X-User-Id header (401 if missing)
) -> ChatResponse:
    try:
        # Run one chat turn; chat_once also enforces thread ownership.
        reply, tid = chat_once(pool, runtime, user_id, thread_id, body.message)
    except HTTPException:
        raise  # already an HTTP error — pass it through untouched
    except ValueError as exc:
        # Ownership/not-found failures from chat_once -> 404.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc
    except Exception as exc:
        # Anything else (e.g. the LLM call failing) -> 500.
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
        ) from exc

    # Only reached on success: bump the thread's updated_at so it sorts to the top.
    touch_thread(pool, thread_id)
    return ChatResponse(reply=reply, thread_id=tid)


@router.post("/{thread_id}/chat/stream")
def chat_in_thread_stream(
    thread_id: str,
    body: ChatRequest,
    pool: PoolDependency,
    runtime: RuntimeDependency,
    user_id: UserIdDependency,
) -> StreamingResponse:
    # Ownership check up front so failures return a clean 404 before streaming.
    try:
        events = stream_chat_once(pool, runtime, user_id, thread_id, body.message)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc

    def event_stream():
        try:
            for event in events:
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as exc:  # surface errors to the client as an SSE event
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
        else:
            # Bump updated_at only after a successful turn.
            touch_thread(pool, thread_id)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
