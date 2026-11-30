from __future__ import annotations

from fastapi import APIRouter

from chatup.api.deps import PoolDependency, UserIdDependency
from chatup.schema.api import ThreadResponse
from chatup.services.threads import list_user_threads

router = APIRouter(prefix="/api/threads", tags=["threads"])


@router.get("/", response_model=list[ThreadResponse])
def list_threads(user_id: UserIdDependency, pool: PoolDependency) -> list[ThreadResponse]:
    threads = list_user_threads(pool, user_id)
    return [
        ThreadResponse(
            thread_id=thread["thread_id"],
            title=thread["title"],
            created_at=thread["created_at"].isoformat(),
            updated_at=thread["updated_at"].isoformat(),
        )
        for thread in threads
    ]
