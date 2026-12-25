"""All settings come from environment variables (or .env). Production refuses unsafe defaults."""
from functools import lru_cache
from typing import List, Literal

from cryptography.fernet import Fernet
from pydantic import AliasChoices, ConfigDict, Field
from pydantic_settings import BaseSettings

DEFAULT_SECRET = "change-me-in-production"


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Fails closed: anything that does not say it is development or a test is production.
    app_env: Literal["development", "test", "production"] = "production"

    mongodb_uri: str = "mongodb://127.0.0.1:27017/leetcode_tracker_development"
    mongodb_db: str = Field("grindmate-db", validation_alias=AliasChoices("MONGODB_DB_NAME", "mongodb_db"))

    secret_key: str = DEFAULT_SECRET
    encryption_key: str = ""
    access_token_cookie_name: str = "session"
    refresh_token_cookie_name: str = "refresh_token"
    csrf_token_cookie_name: str = "csrf_token"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    backend_base_url: str = "http://localhost:8000"
    frontend_origins: str = (
        "http://localhost:5173,http://localhost:3000,"
        "https://grind-mate-ai.vercel.app,https://grindmate-ai.vercel.app"
    )
    # How many reverse proxies sit in front of the app. 0 means X-Forwarded-For is ignored.
    trusted_proxy_count: int = 0

    # Language models. Server keys are only ever used for the free Groq tier.
    groq_api_key: str | None = None
    groq_default_model: str = "openai/gpt-oss-20b"
    free_requests_per_day: int = 30
    free_tokens_per_day: int = 40_000
    global_free_requests_per_day: int = 100
    global_free_tokens_per_day: int = 180_000
    max_concurrent_requests_per_user: int = 2
    llm_timeout_seconds: float = 45.0

    # Problem text is fetched from LeetCode's public GraphQL endpoint and cached.
    leetcode_content_fetch: bool = True
    dataset_sources: str = ""  # JSON list; a source needs a "permission" note before anything is fetched
    dataset_dir: str = ""
    snapshot_retention_days: int = 180
    tutor_retention_days: int = 90

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def frontend_origins_list(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.frontend_origins.split(",") if o.strip()]

    def startup_problems(self) -> list[str]:
        """Settings that are unsafe in production."""
        problems = []
        if self.secret_key == DEFAULT_SECRET or len(self.secret_key) < 32:
            problems.append("SECRET_KEY must be a random value of at least 32 characters")
        try:
            Fernet(self.encryption_key.encode())
        except (ValueError, TypeError):
            problems.append("ENCRYPTION_KEY must be a Fernet key")
        if "*" in self.frontend_origins:
            problems.append("FRONTEND_ORIGINS must list exact origins")
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
