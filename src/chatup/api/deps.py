from __future__ import annotations

from fastapi import Header, HTTPException, Request, status
from fastapi.params import Depends
from typing_extensions import Annotated
from psycopg_pool import ConnectionPool
from sqlalchemy.orm import Session

from chatup.agents.runtime import AppRuntime
from chatup.db.session import dispose_engine, get_session


def get_pool(request: Request) -> ConnectionPool:
    """Return the application-wide psycopg connection pool."""
    return request.app.state.pool


def get_runtime(request: Request) -> AppRuntime:
    """Return the application-wide agent runtime (checkpointer + agent)."""
    return request.app.state.runtime


def require_user_id(x_user_id: str | None = Header(default=None)) -> str:
    if not x_user_id or not x_user_id.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-User-Id header.",
        )
    return x_user_id.strip()


def shutdown_runtime() -> None:
    dispose_engine()


UserIdDependency = Annotated[str , Depends(require_user_id)] # Whenever you want to use the user_id in your endpoint, you can use this dependency. FastAPI will automatically call the require_user_id function and provide the user_id to your endpoint.
SessionDependency = Annotated[Session, Depends(get_session)] # Yields a SQLAlchemy session per request; closed automatically when the request finishes.
PoolDependency = Annotated[ConnectionPool, Depends(get_pool)] # Injects the shared psycopg connection pool created at app startup.
RuntimeDependency = Annotated[AppRuntime, Depends(get_runtime)] # Injects the shared agent runtime (PostgresSaver-backed) created at app startup.
