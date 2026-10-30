"""Nexsas AI Outreach Platform — Configuration via environment variables."""

import logging
from functools import lru_cache
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Environment
    env_name: str = "development" # development, test, production

    # Application
    app_name: str = "Nexsas AI Outreach"
    app_url: str = "http://localhost:3000"
    backend_url: str = "http://localhost:8000"
    debug: bool = True

    # Database
    database_url: str = "postgresql+asyncpg://nexsas:nexsas_dev@localhost:5432/nexsas"
    database_url_sync: str = "postgresql://nexsas:nexsas_dev@localhost:5432/nexsas"

    # Auth & JWT
    auth_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080 # 7 days

    # CORS
    allowed_cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Encryption (for SMTP credentials, API keys)
    encryption_key: str = "change-me-32-byte-hex-key"

    # Valkey / Redis
    valkey_url: str = "valkey://localhost:6379/0"

    # Groq AI Inference
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    groq_timeout_seconds: float = 30.0
    groq_max_retries: int = 3
    ai_max_concurrent_requests: int = 10

    # Ollama Fallback / Local
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3:latest"

    # Mailbox OAuth Configuration (Google & Microsoft)
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/v1/mailboxes/oauth/google/callback"

    microsoft_client_id: str = ""
    microsoft_client_secret: str = ""
    microsoft_redirect_uri: str = "http://localhost:8000/api/v1/mailboxes/oauth/microsoft/callback"

    # Mailbox Synchronization & AI Analysis Pipeline
    email_sync_interval_minutes: int = 5
    ai_analysis_batch_size: int = 10
    ai_analysis_rate_limit_per_hour: int = 100

    # Mailpit (Development email)
    smtp_test_host: str = "localhost"
    smtp_test_port: int = 1025

    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "nexsas_minio"
    minio_secret_key: str = "nexsas_minio_secret"
    minio_bucket: str = "nexsas"
    minio_use_ssl: bool = False

    # n8n
    n8n_url: str = "http://localhost:5678"
    n8n_webhook_secret: str = "change-me"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


def validate_production_secrets(settings: Settings) -> None:
    """Production mode startup safety guard. Refuses startup if unsafe defaults are detected."""
    if settings.env_name.lower() in ("production", "prod"):
        if settings.auth_secret in ("change-me-in-production", "secret", "dev", "123456"):
            raise ValueError(
                "CRITICAL PRODUCTION SECURITY FAILURE: Default development auth_secret detected in production mode! "
                "Set a strong secret in environment variable AUTH_SECRET."
            )
        if "sqlite" in settings.database_url.lower():
            raise ValueError(
                "CRITICAL PRODUCTION SECURITY FAILURE: SQLite database is prohibited in production mode! "
                "Configure PostgreSQL in DATABASE_URL."
            )
        logger.info("[Config] Production configuration validated successfully.")


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
