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


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables with safe defaults."""

    app_name: str = os.getenv("APP_NAME", "LeadFlow AI")
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./leadflow.db")

    # AI / Gemini Configuration
    ai_provider: str = os.getenv("AI_PROVIDER", "gemini")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    gemini_timeout_seconds: float = _parse_positive_float(
        os.getenv("GEMINI_TIMEOUT_SECONDS", "20"),
        default=20.0,
    )


settings = Settings()
