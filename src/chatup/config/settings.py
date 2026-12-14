from __future__ import annotations

import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Postgres
    postgres_user: str = "chatup"
    postgres_password: str = "chatup"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "chatup"

    # Postgres connection pool (psycopg_pool)
    postgres_pool_min_size: int = 1
    postgres_pool_max_size: int = 10
    postgres_pool_open: bool = True

    # LangSmith tracing (optional)
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = ""

    # E2B sandboxes (optional) — enabled only when e2b_api_key is set.
    e2b_api_key: str = ""
    e2b_sandbox_timeout_seconds: int = 600   # idle per-thread sandbox lifetime
    e2b_execution_timeout_seconds: int = 60  # timeout for one run_code / shell command

    # Models
    groq_api_key: str = ""
    chat_model: str = "llama-3.3-70b-versatile"
    # Model used to summarize long threads; falls back to memory_model when unset
    # (see Settings.effective_summarization_model) so it inherits the small/cheap
    # model the deployment already configures.
    summarization_model: str = ""
    memory_model: str = "llama-3.1-8b-instant"

    background_schedule_interval: int = 5  # seconds before background memory updates run

    # Context compaction — summarize long threads to stay within the model window.
    compaction_auto_enabled: bool = True   # auto-compact before the next model turn
    compaction_trigger_messages: int = 30  # compact once the thread hits this many messages
    compaction_trigger_tokens: int = 50000  # or once estimated tokens reach this
    compaction_keep_messages: int = 20     # recent messages left live after compaction

    @property
    def effective_summarization_model(self) -> str:
        """Summarization model, defaulting to memory_model when not set."""
        return self.summarization_model or self.memory_model

    @property
    def database_url(self) -> str:
        """SQLAlchemy URL (psycopg3 dialect) — used by the ORM and Alembic."""
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def postgres_dsn(self) -> str:
        """Plain libpq DSN — used by psycopg / psycopg_pool (no dialect prefix)."""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def postgres_row_factory(self):
        """Return query rows as dicts so repositories can return dict records."""
        from psycopg.rows import dict_row

        return dict_row


def _export_provider_env(settings: Settings) -> None:
    """Copy provider settings into os.environ before any model client reads them.

    Pydantic loads ``.env`` into ``Settings`` only. LangChain and LangSmith read
    the process environment (and LangSmith caches those lookups), so mirror the
    relevant values into ``os.environ`` here.
    """
    if settings.groq_api_key:
        os.environ.setdefault("GROQ_API_KEY", settings.groq_api_key)
    if settings.e2b_api_key:
        os.environ.setdefault("E2B_API_KEY", settings.e2b_api_key)
    if settings.langsmith_tracing:
        os.environ["LANGSMITH_TRACING"] = "true"
    if settings.langsmith_api_key:
        os.environ.setdefault("LANGSMITH_API_KEY", settings.langsmith_api_key)
    if settings.langsmith_project:
        os.environ.setdefault("LANGSMITH_PROJECT", settings.langsmith_project)
    try:
        from langsmith.utils import get_env_var

        get_env_var.cache_clear()
    except Exception:
        # LangSmith not installed or no cached env lookups yet — nothing to clear.
        pass


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    _export_provider_env(settings)
    return settings
