from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from chatup.api.deps import RuntimeDependency, UserIdDependency
from chatup.schema.api import MemoryListResponse
from chatup.services.memory import list_all_memory, list_memory_by_user

router = APIRouter(prefix="/api/memory", tags=["memory"])

_VALID_MEMORY_TYPES = {"semantic", "episodic", "profile", "procedural"}


@router.get("/", response_model=MemoryListResponse)
def list_memory(
    user_id: UserIdDependency, runtime: RuntimeDependency
) -> MemoryListResponse:
    data = list_all_memory(runtime, user_id)
    return MemoryListResponse(**data)


@router.get("/{memory_type}", response_model=list[dict])
def list_memory_by_type(
    memory_type: str,
    user_id: UserIdDependency,
    runtime: RuntimeDependency,
) -> list[dict]:
    if memory_type not in _VALID_MEMORY_TYPES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown memory type '{memory_type}'.",
        )
    return list_memory_by_user(runtime, user_id, memory_type)

