from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Career Mentor"
    app_env: str = "development"
    debug: bool = True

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

    github_client_id: str
    github_client_secret: str
    github_redirect_uri: str = "http://127.0.0.1:8000/github/callback"

    jsearch_api_key: str


settings = Settings()
