from __future__ import annotations

from fastapi import APIRouter
from chatup.api.deps import UserIdDependency

from chatup.schema.api import MemoryListResponse

router = APIRouter(prefix="/api/memory", tags=["memory"])


@router.get("/", response_model=MemoryListResponse)
def list_memory(user_id: UserIdDependency) -> MemoryListResponse:
    return MemoryListResponse(
        semantic=[],
        episodic=[],
        profile=[],
        procedural=[],
    )
