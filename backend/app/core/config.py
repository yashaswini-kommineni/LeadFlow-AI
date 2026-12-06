"""Environment-based application configuration for LeadFlow AI."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Load variables from a local .env file if present; does not override real OS env vars.
load_dotenv()


def _parse_positive_float(raw_value: str, default: float) -> float:
    """Parse a positive float from environment text, falling back safely."""
    try:
        parsed = float(raw_value)
        return parsed if parsed > 0 else default
    except (TypeError, ValueError):
        return default


def _parse_non_negative_float(raw_value: str, default: float) -> float:
    """Parse a non-negative float from environment text, falling back safely."""
    try:
        parsed = float(raw_value)
        return parsed if parsed >= 0 else default
    except (TypeError, ValueError):
        return default


def _parse_positive_int(raw_value: str, default: int) -> int:
    """Parse a positive integer from environment text, falling back safely."""
    try:
        parsed = int(raw_value)
        return parsed if parsed > 0 else default
    except (TypeError, ValueError):
        return default


def _parse_bool(raw_value: str, default: bool) -> bool:
    """Parse a boolean flag from environment text."""
    normalized = raw_value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return default


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables with safe defaults."""

    app_name: str = os.getenv("APP_NAME", "LeadFlow AI")
    app_env: str = os.getenv("APP_ENV", "development")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    log_to_file: bool = _parse_bool(os.getenv("LOG_TO_FILE", "false"), default=False)
    cors_origins: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./leadflow.db")
    company_name: str = os.getenv("COMPANY_NAME", "NovaTech Services")
    company_email: str = os.getenv("COMPANY_EMAIL", "sales@novatech.example.com")

    # AI / Gemini Configuration & Bounded Retries
    ai_provider: str = os.getenv("AI_PROVIDER", "gemini")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    gemini_timeout_seconds: float = _parse_positive_float(
        os.getenv("GEMINI_TIMEOUT_SECONDS", "20"),
        default=20.0,
    )
    ai_max_attempts: int = _parse_positive_int(os.getenv("AI_MAX_ATTEMPTS", "3"), default=3)
    ai_retry_base_delay_seconds: float = _parse_non_negative_float(
        os.getenv("AI_RETRY_BASE_DELAY_SECONDS", "1"),
        default=1.0,
    )
    ai_retry_max_delay_seconds: float = _parse_non_negative_float(
        os.getenv("AI_RETRY_MAX_DELAY_SECONDS", "4"),
        default=4.0,
    )

    # Duplicate Detection, Follow-up & Admin Security
    follow_up_after_hours: int = _parse_positive_int(
        os.getenv("FOLLOW_UP_AFTER_HOURS", "24"),
        default=24,
    )
    admin_token: str = os.getenv("ADMIN_TOKEN", "")

    email_mode: str = os.getenv("EMAIL_MODE", "draft")
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = _parse_positive_int(os.getenv("SMTP_PORT", "587"), default=587)
    smtp_username: str = os.getenv("SMTP_USERNAME", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_use_tls: bool = _parse_bool(os.getenv("SMTP_USE_TLS", "true"), default=True)
    smtp_use_ssl: bool = _parse_bool(os.getenv("SMTP_USE_SSL", "false"), default=False)
    smtp_timeout_seconds: float = _parse_positive_float(
        os.getenv("SMTP_TIMEOUT_SECONDS", "15"),
        default=15.0,
    )


settings = Settings()
