from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from chatup.api.deps import PoolDependency, RuntimeDependency, UserIdDependency
from chatup.schema.api import ThreadCreate, ThreadResponse, ThreadUpdate
from chatup.services.threads import (
    create_thread,
    delete_thread,
    list_user_threads,
    rename_thread,
)

router = APIRouter(prefix="/api/threads", tags=["threads"])


@router.get("/", response_model=list[ThreadResponse])
def list_threads(user_id: UserIdDependency, pool: PoolDependency) -> list[ThreadResponse]:
    threads = list_user_threads(pool, user_id)
    return [
        ThreadResponse(
            thread_id=thread["thread_id"],
            title=thread["title"],
            created_at=thread["created_at"],
            updated_at=thread["updated_at"],
        )
        for thread in threads
    ]


@router.post("/", response_model=ThreadResponse, status_code=status.HTTP_201_CREATED)
def create_new_thread(
    request: ThreadCreate,
    user_id: UserIdDependency,
    pool: PoolDependency,
) -> ThreadResponse:
    thread = create_thread(pool, user_id, request.title)
    return ThreadResponse(
        thread_id=thread["thread_id"],
        title=thread["title"],
        created_at=thread["created_at"],
        updated_at=thread["updated_at"],
    )


@router.patch("/{thread_id}", response_model=ThreadResponse)
def update_thread(
    thread_id: str,
    request: ThreadUpdate,
    user_id: UserIdDependency,
    pool: PoolDependency,
) -> ThreadResponse:
    try:
        thread = rename_thread(pool, user_id, thread_id, request.title)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    if thread is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Thread not found."
        )
    return ThreadResponse(
        thread_id=thread["thread_id"],
        title=thread["title"],
        created_at=thread["created_at"],
        updated_at=thread["updated_at"],
    )


@router.delete("/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_thread(
    thread_id: str,
    user_id: UserIdDependency,
    pool: PoolDependency,
    runtime: RuntimeDependency,
) -> None:
    deleted = delete_thread(pool, runtime, user_id, thread_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Thread not found."
        )
