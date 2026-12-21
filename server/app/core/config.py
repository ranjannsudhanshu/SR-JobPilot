from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SR JobPilot"
    app_env: str = "development"

    database_url: str = "sqlite:///./sr_jobpilot.db"

    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    frontend_url: str = "http://127.0.0.1:5173"
    # Comma-separated administrator email allowlist; never controlled by public signup.
    admin_emails: str = ""
    redis_url: str | None = None
    resume_upload_dir: str | None = None
    resume_storage_persistent: bool = False

    # Optional OpenAI-compatible model endpoint for grounded career assistance.
    ai_api_key: str | None = None
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-4o-mini"
    ai_request_timeout_seconds: int = 35

    gmail_client_id: str | None = None
    gmail_client_secret: str | None = None
    gmail_redirect_uri: str | None = None
    gmail_token_encryption_key: str | None = None

    # Comma-separated public ATS board identifiers configured by the operator.
    greenhouse_boards: str = ""
    lever_sites: str = ""
    ashby_boards: str = ""

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
