from __future__ import annotations

from fastapi import APIRouter, status

from chatup.api.deps import PoolDependency, UserIdDependency
from chatup.schema.api import ThreadCreate, ThreadResponse
from chatup.services.threads import create_thread, list_user_threads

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
