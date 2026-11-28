from __future__ import annotations

from fastapi import APIRouter
from chatup.api.deps import UserIdDependency

from chatup.schema.api import ThreadResponse

router = APIRouter(prefix="/api/threads", tags=["threads"])


@router.get("/", response_model=list[ThreadResponse])
def list_threads(user_id: UserIdDependency) -> list[ThreadResponse]:
    return []
