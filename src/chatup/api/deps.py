from __future__ import annotations

from fastapi import Header, HTTPException, status
from fastapi.params import Depends
from typing_extensions import Annotated


def require_user_id(x_user_id: str | None = Header(default=None)) -> str:
    if not x_user_id or not x_user_id.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-User-Id header.",
        )
    return x_user_id.strip()


def shutdown_runtime() -> None:
    return None

UserIdDependency = Annotated[str , Depends(require_user_id)] # Whenever you want to use the user_id in your endpoint, you can use this dependency. FastAPI will automatically call the require_user_id function and provide the user_id to your endpoint.
