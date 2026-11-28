from __future__ import annotations

from fastapi import APIRouter

from chatup.schema.api import LoginRequest, UserResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=UserResponse)
def login(request: LoginRequest) -> UserResponse:
    return UserResponse(
        user_id=request.user_id.strip(),
        display_name=request.display_name.strip(),
    )
