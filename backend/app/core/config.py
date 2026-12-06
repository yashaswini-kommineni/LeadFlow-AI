"""Environment-based application configuration for LeadFlow AI."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Load variables from a local .env file if present; does not override real OS env vars.
load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables with safe defaults."""

    app_name: str = os.getenv("APP_NAME", "LeadFlow AI")
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./leadflow.db")


settings = Settings()
