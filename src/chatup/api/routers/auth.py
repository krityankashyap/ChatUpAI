from __future__ import annotations

from fastapi import APIRouter

from chatup.api.deps import PoolDependency
from chatup.schema.api import LoginRequest, UserResponse
from chatup.services.users import login_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=UserResponse)
def login(request: LoginRequest, pool: PoolDependency) -> UserResponse:
    display_name = request.display_name.strip() if request.display_name else None
    user = login_user(
        pool,
        user_id=request.user_id.strip(),
        display_name=display_name or None,
    )
    return UserResponse(
        user_id=user["user_id"],
        display_name=user["display_name"],
    )
