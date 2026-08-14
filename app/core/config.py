from pathlib import Path
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_ENV_FILE = ".env.local" if Path(".env.local").is_file() else ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Career Mentor"
    app_env: str = "development"
    debug: bool = True

    allowed_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5731",
    ]

    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 43200

    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/career_coach"
    )

    CLOUDINARY_CLOUD_NAME: str
    CLOUDINARY_API_KEY: str
    CLOUDINARY_API_SECRET: str

    openai_base_url: str = "http://localhost:11434/v1"
    openai_api_key: str = "ollama"
    openai_model: str = "qwen3.5:9b"
    # Optional override for mentor context meter (tokens). When unset, resolved per model.
    openai_context_limit: int | None = None

    github_client_id: str
    github_client_secret: str
    github_redirect_uri: str = "http://127.0.0.1:8000/github/callback"
    # Where OAuth should send the browser after /github/callback
    frontend_origin: str = "http://localhost:5173"

    jsearch_api_key: str

    encryption_key: str
    llm_daily_budget_usd: float = 1.0

    rate_limit_llm_per_minute: int = 20
    rate_limit_write_per_minute: int = 60
    redis_url: str = "redis://localhost:6379"

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}

    @model_validator(mode="after")
    def _check_production_safety(self) -> "Settings":
        if not self.is_production:
            return self
        if self.jwt_secret_key == "change-me-in-production":
            raise ValueError("JWT_SECRET_KEY is still the default value")
        if len(self.jwt_secret_key.encode()) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 bytes")
        if self.debug:
            raise ValueError("DEBUG must be false in production")
        return self


settings = Settings()
