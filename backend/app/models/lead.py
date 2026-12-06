"""SQLAlchemy ORM model for business leads."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.constants import EmailStatus, ProcessingStatus
from backend.app.core.database import Base


def _utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Lead(Base):
    """Database table storing submitted leads, AI analysis, and email status."""

    __tablename__ = "leads"

    # Unique primary key for each lead record
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)

    # Original customer submission fields
    customer_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(150), nullable=False)
    service_required: Mapped[str] = mapped_column(String(100), nullable=False)
    enquiry_description: Mapped[str] = mapped_column(Text, nullable=False)

    # AI analysis fields (populated in Phase 3; remain NULL in Phase 2)
    requested_service: Mapped[str | None] = mapped_column(String(100), nullable=True)
    lead_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    priority: Mapped[str | None] = mapped_column(String(20), nullable=True)
    priority_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_requirements: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Workflow and email status tracking
    processing_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=ProcessingStatus.PENDING.value,
    )
    email_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=EmailStatus.PENDING.value,
    )

    # Planned fields for email draft, human approval & follow-up features
    email_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    email_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    email_approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    follow_up_needed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    follow_up_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    follow_up_resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Deterministic SHA-256 fingerprint preventing duplicate submissions at DB level
    duplicate_fingerprint: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )

    # Error traceability and retry tracking
    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    email_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # UTC audit timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    email_attempts = relationship(
        "EmailAttempt",
        back_populates="lead",
        cascade="all, delete-orphan",
        order_by="EmailAttempt.id",
    )
