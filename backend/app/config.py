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
    # Public base URL of the API as recipients' mail providers can reach it
    # (used for one-click List-Unsubscribe). Empty = "<backend_url>/api/v1".
    public_api_url: str = ""

    # Bulk sending pipeline
    # Optional shared SMTP relay (Amazon SES / Resend / Postmark / Mailgun all offer SMTP).
    # When bulk_smtp_host is empty, each mailbox's own SMTP credentials are used.
    bulk_smtp_host: str = ""
    bulk_smtp_port: int = 587
    bulk_smtp_username: str = ""
    bulk_smtp_password: str = ""
    bulk_smtp_encryption: str = "TLS"       # TLS (STARTTLS), SSL, or NONE
    bulk_rate_per_second: float = 14.0      # per worker process; SES default quota is 14/s
    bulk_connections: int = 4               # parallel SMTP connections per batch
    bulk_batch_size: int = 500              # emails claimed per batch
    bulk_cycle_seconds: int = 50            # max wall time of one send cycle
    bulk_max_attempts: int = 4
    bulk_daily_quota: int = 0               # provider 24h quota across the platform; 0 = unlimited
    bulk_stale_after_seconds: int = 600     # SENDING rows older than this are returned to the queue
    bulk_socket_timeout: int = 20
    bulk_enqueue_chunk: int = 2000          # recipients turned into queued emails per DB transaction
    bulk_enqueue_per_tick: int = 20000      # max recipients one campaign enqueues per scheduler run
    # Sender-domain authentication (Stage 1: customer domains)
    mail_dkim_selector: str = "sandesh"
    mail_spf_include: str = ""            # e.g. "_spf.resend.com" or your own sending host; blank = SPF only needs to exist
    mail_dmarc_report_address: str = ""    # blank = dmarc@<customer domain>
    mail_require_verified_domain: bool = True
    # Own sending engine (direct-to-MX). Needs a server with outbound port 25, a clean dedicated IP and matching rDNS.
    direct_enabled: bool = False            # master switch; domains must also be set to transport=direct
    direct_helo_hostname: str = ""          # must resolve to the sending IP and match its reverse DNS
    direct_source_ip: str = ""              # bind outgoing connections to this IP (blank = OS default)
    direct_port: int = 25
    direct_require_tls: bool = False        # refuse to deliver to servers without STARTTLS
    direct_domain_rate: float = 5.0         # messages per second per recipient domain (be polite to Gmail/Outlook)
    direct_max_per_connection: int = 100
    direct_connect_timeout: int = 15
    direct_fallback_to_relay: bool = True   # if no MX is reachable, send through the relay instead of retrying later
    direct_return_path_domain: str = ""     # e.g. bounces.example.com; enables VERP bounce addresses b+<id>@domain
    inbound_smtp_host: str = "0.0.0.0"
    inbound_smtp_port: int = 2525           # run on 25 in production
    resend_webhook_secret: str = ""       # whsec_... from Resend; enables POST /inbound/resend
    webhook_max_attempts: int = 8
    bulk_inline_worker: bool = True         # run the send loop inside the API when no Celery broker is up

    # Outbound email
    email_max_attempts: int = 3
    email_retry_base_seconds: int = 300

    # Database
    database_url: str = "postgresql+asyncpg://nexsas:nexsas_dev@localhost:5432/nexsas"
    database_url_sync: str = "postgresql://nexsas:nexsas_dev@localhost:5432/nexsas"

    # Auth & JWT
    auth_provider: str = "both"  # arlo | local | both
    auth_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080 # 7 days

    # Arlo Auth (https://auth.arlotechnologies.in/docs)
    arlo_api_url: str = ""        # e.g. https://auth.arlotechnologies.in
    arlo_client_id: str = ""      # public client ID: arlo_pub_...
    arlo_secret_key: str = ""     # optional server key: arlo_sk_... (never expose to browser)
    arlo_jwks_verify: bool = True # verify RS256 at+jwt access tokens using /.well-known/jwks.json

    # CORS
    api_rate_per_minute: int = 600  # per API key; 0 disables
    billing_provider: str = "mock"  # mock | stripe
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    allowed_cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Encryption (for SMTP credentials, API keys)
    encryption_key: str = "change-me-32-byte-hex-key"

    # Valkey / Redis
    valkey_url: str = "redis://localhost:6379/0"
    # Set (e.g. redis://localhost:6379/1) to share API rate limits across workers; empty = per-process limit
    rate_limit_redis_url: str = ""

    # Groq AI Inference
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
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
    n8n_api_key: str = ""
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
        if settings.encryption_key in ("change-me-32-byte-hex-key", "generate-a-32-byte-hex-key-here", ""):
            raise ValueError(
                "CRITICAL PRODUCTION SECURITY FAILURE: Default or missing encryption_key detected in production mode! "
                "Set a valid Fernet key in ENCRYPTION_KEY."
            )
        if settings.n8n_webhook_secret in ("change-me", ""):
            raise ValueError(
                "CRITICAL PRODUCTION SECURITY FAILURE: Default or missing n8n_webhook_secret detected in production mode!"
            )
        if settings.debug:
            raise ValueError(
                "CRITICAL PRODUCTION SECURITY FAILURE: DEBUG must be false in production mode!"
            )
        logger.info("[Config] Production configuration validated successfully.")


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
