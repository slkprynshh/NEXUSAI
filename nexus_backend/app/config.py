"""
Application settings, loaded from environment variables (.env in dev).
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


import socket

def _default_db_url() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.5)
        s.connect(("127.0.0.1", 5432))
        s.close()
        return "postgresql+asyncpg://nexus_app:nexus_app_pw@localhost:5432/nexus"
    except Exception:
        return "sqlite+aiosqlite:///./nexus.db"

def _default_worker_db_url() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.5)
        s.connect(("127.0.0.1", 5432))
        s.close()
        return "postgresql+asyncpg://nexus_worker:nexus_worker_pw@localhost:5432/nexus"
    except Exception:
        return "sqlite+aiosqlite:///./nexus.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database — default to Postgres if port 5432 open, else SQLite fallback for dev
    database_url: str = _default_db_url()
    worker_database_url: str = _default_worker_db_url()

    # Auth — demo bearer-token auth for local dev. Swap for Clerk/Supabase
    # Auth in production (blueprint 4.7 tech stack table).
    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"

    # Model router (blueprint 4.4) — provider API keys. All optional: if
    # none are set, the router falls back to MockLLMClient so the whole
    # backend runs fully offline out of the box.
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None

    # Tool broker (blueprint 4.6, 7.3) — search/fetch provider keys.
    # Optional: falls back to a mock search index if unset.
    tavily_api_key: str | None = None

    # Run engine limits (blueprint 4.4 admission control)
    default_max_steps: int = 20
    default_max_seconds: int = 900
    max_retries: int = 3

    # Worker loop
    worker_poll_interval_seconds: float = 0.5


settings = Settings()
