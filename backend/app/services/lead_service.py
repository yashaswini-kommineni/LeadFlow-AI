"""Service layer for lead persistence, duplicate detection, AI status updates, and retrieval."""

import hashlib
import json

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.constants import EmailStatus, ProcessingStatus
from backend.app.models.lead import Lead
from backend.app.schemas.ai import AIAnalysis
from backend.app.schemas.lead import LeadCreate


class DuplicateLeadError(Exception):
    """Raised when a submitted lead matches an existing lead fingerprint."""

    def __init__(self, message: str = "Duplicate lead submission detected.") -> None:
        super().__init__(message)
        self.message = message


class DatabaseOperationError(Exception):
    """Raised when a database read or write fails unexpectedly."""

    def __init__(
        self,
        message: str = "Unable to save or retrieve lead data due to a database error. Please retry.",
    ) -> None:
        super().__init__(message)
        self.message = message


def normalize_text(value: str) -> str:
    """Collapse repeated whitespace and lowercase text for deterministic comparison."""
    return " ".join(value.strip().split()).lower()


def generate_duplicate_fingerprint(
    email: str,
    customer_name: str,
    company_name: str,
    service_required: str,
    enquiry_description: str,
) -> str:
    """Compute a deterministic SHA-256 hex digest from normalized lead fields.

    Uses JSON array serialization so field boundaries remain unambiguous even if
    individual fields contain delimiters such as '|' or ','.
    """
    normalized_parts = [
        normalize_text(email),
        normalize_text(customer_name),
        normalize_text(company_name),
        normalize_text(service_required),
        normalize_text(enquiry_description),
    ]
    canonical_payload = json.dumps(
        normalized_parts,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()


def _is_duplicate_fingerprint_integrity_error(db: Session, fingerprint: str, exc: IntegrityError) -> bool:
    """Determine whether an IntegrityError was caused specifically by duplicate_fingerprint."""
    error_text = str(exc.orig).lower() if exc.orig is not None else str(exc).lower()
    if "duplicate_fingerprint" in error_text:
        return True
    try:
        existing = db.scalar(
            select(Lead.id).where(Lead.duplicate_fingerprint == fingerprint)
        )
        return existing is not None
    except SQLAlchemyError:
        return False


def create_lead(db: Session, payload: LeadCreate) -> Lead:
    """Persist a validated lead after checking for duplicate submissions."""
    fingerprint = generate_duplicate_fingerprint(
        email=str(payload.email),
        customer_name=payload.customer_name,
        company_name=payload.company_name,
        service_required=payload.service_required.value,
        enquiry_description=payload.enquiry_description,
    )

    try:
        existing_id = db.scalar(
            select(Lead.id).where(Lead.duplicate_fingerprint == fingerprint)
        )
    except SQLAlchemyError as exc:
        raise DatabaseOperationError() from exc

    if existing_id is not None:
        raise DuplicateLeadError(
            "A matching enquiry from this customer has already been submitted."
        )

    lead = Lead(
        customer_name=payload.customer_name,
        email=str(payload.email),
        company_name=payload.company_name,
        service_required=payload.service_required.value,
        enquiry_description=payload.enquiry_description,
        processing_status=ProcessingStatus.PENDING.value,
        email_status=EmailStatus.PENDING.value,
        duplicate_fingerprint=fingerprint,
        retry_count=0,
    )

    try:
        db.add(lead)
        db.commit()
        db.refresh(lead)
        return lead
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_fingerprint_integrity_error(db, fingerprint, exc):
            raise DuplicateLeadError(
                "A matching enquiry from this customer has already been submitted."
            ) from exc
        raise DatabaseOperationError() from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise DatabaseOperationError() from exc


def mark_lead_analyzing(db: Session, lead: Lead) -> Lead:
    """Transition a committed lead to ANALYZING before calling the external LLM."""
    try:
        lead.processing_status = ProcessingStatus.ANALYZING.value
        db.commit()
        db.refresh(lead)
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but updating status to ANALYZING failed."
        ) from exc


def save_lead_analysis(db: Session, lead: Lead, analysis: AIAnalysis) -> Lead:
    """Persist validated AI analysis fields and mark the lead as ANALYZED."""
    try:
        lead.requested_service = analysis.requested_service.value
        lead.lead_category = analysis.lead_category.value
        lead.priority = analysis.priority.value
        lead.priority_reason = analysis.priority_reason
        lead.primary_requirements = analysis.primary_requirements
        lead.summary = analysis.summary
        lead.processing_status = ProcessingStatus.ANALYZED.value
        lead.processing_error = None
        db.commit()
        db.refresh(lead)
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but persisting AI analysis failed. Please review or retry."
        ) from exc


def mark_lead_manual_review(db: Session, lead: Lead, error_message: str) -> Lead:
    """Flag a committed lead for MANUAL_REVIEW without storing unvalidated AI fields."""
    try:
        lead.processing_status = ProcessingStatus.MANUAL_REVIEW.value
        lead.processing_error = error_message
        db.commit()
        db.refresh(lead)
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but recording the AI fallback status failed."
        ) from exc


def get_leads(db: Session, limit: int = 20, offset: int = 0) -> tuple[list[Lead], int]:
    """Return a paginated list of leads ordered newest-first, plus total count."""
    try:
        total = db.scalar(select(func.count()).select_from(Lead)) or 0
        items = list(
            db.scalars(
                select(Lead).order_by(Lead.id.desc()).offset(offset).limit(limit)
            ).all()
        )
        return items, total
    except SQLAlchemyError as exc:
        raise DatabaseOperationError(
            "Unable to retrieve leads due to a database error. Please retry."
        ) from exc


def get_lead_by_id(db: Session, lead_id: int) -> Lead | None:
    """Return a single lead by primary key ID, or None if not found."""
    try:
        return db.get(Lead, lead_id)
    except SQLAlchemyError as exc:
        raise DatabaseOperationError(
            "Unable to retrieve lead due to a database error. Please retry."
        ) from exc
