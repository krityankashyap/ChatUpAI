from __future__ import annotations

from fastapi import APIRouter
from chatup.api.deps import UserIdDependency

from chatup.schema.api import MessageResponse

router = APIRouter(prefix="/api/threads", tags=["threads"])


@router.get("/{thread_id}/messages", response_model= MessageResponse)
def list_messages(thread_id: str, user_id: UserIdDependency) -> MessageResponse:
    return MessageResponse(thread_id=thread_id, messages=[])
