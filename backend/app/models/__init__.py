"""SQLAlchemy ORM models package."""

from backend.app.models.email_attempt import EmailAttempt
from backend.app.models.lead import Lead

__all__ = ["Lead", "EmailAttempt"]
