"""Service layer for lead persistence, duplicate detection, status updates, and retrieval."""

from datetime import datetime, timedelta, timezone
import hashlib
import json

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.constants import EmailStatus, ProcessingStatus
from backend.app.core.logging_config import get_logger
from backend.app.models.email_attempt import EmailAttempt
from backend.app.models.lead import Lead
from backend.app.schemas.ai import AIAnalysis
from backend.app.schemas.lead import LeadCreate

logger = get_logger("lead_service")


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
    """Compute a deterministic SHA-256 hex digest from normalized lead fields."""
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
        logger.error("stage=duplicate_check event=database_failure")
        raise DatabaseOperationError() from exc

    if existing_id is not None:
        logger.info("stage=duplicate_check event=duplicate_detected existing_lead_id=%s", existing_id)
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
        logger.info("lead_id=%s stage=persistence event=lead_created status=PENDING", lead.id)
        return lead
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_fingerprint_integrity_error(db, fingerprint, exc):
            logger.info("stage=persistence event=duplicate_constraint_triggered")
            raise DuplicateLeadError(
                "A matching enquiry from this customer has already been submitted."
            ) from exc
        logger.error("stage=persistence event=integrity_error")
        raise DatabaseOperationError() from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("stage=persistence event=database_failure")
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
        logger.error("lead_id=%s stage=ai_analysis event=database_failure_before_ai", lead.id)
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but updating status to ANALYZING failed."
        ) from exc


def save_lead_analysis(db: Session, lead: Lead, analysis: AIAnalysis, retry_count: int = 0) -> Lead:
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
        lead.retry_count = retry_count
        db.commit()
        db.refresh(lead)
        logger.info(
            "lead_id=%s stage=ai_analysis event=completed status=ANALYZED retry_count=%s",
            lead.id,
            retry_count,
        )
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("lead_id=%s stage=ai_analysis event=database_failure_after_ai", lead.id)
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but persisting AI analysis failed. Please review or retry."
        ) from exc


def mark_lead_manual_review(
    db: Session,
    lead: Lead,
    error_message: str,
    retry_count: int = 0,
) -> Lead:
    """Flag a committed lead for MANUAL_REVIEW without storing unvalidated AI fields."""
    try:
        lead.processing_status = ProcessingStatus.MANUAL_REVIEW.value
        lead.processing_error = error_message
        lead.retry_count = retry_count
        db.commit()
        db.refresh(lead)
        logger.warning(
            "lead_id=%s stage=ai_analysis event=manual_review_required retry_count=%s",
            lead.id,
            retry_count,
        )
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("lead_id=%s stage=ai_analysis event=database_failure_manual_review", lead.id)
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but recording the AI fallback status failed."
        ) from exc


def save_generated_email(db: Session, lead: Lead, subject: str, body: str) -> Lead:
    """Persist generated email subject and body before draft/SMTP delivery."""
    try:
        lead.email_subject = subject
        lead.email_body = body
        db.commit()
        db.refresh(lead)
        logger.info("lead_id=%s stage=email_generation event=email_generated", lead.id)
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("lead_id=%s stage=email_generation event=database_failure", lead.id)
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but storing the generated email failed."
        ) from exc


def mark_email_draft(
    db: Session,
    lead: Lead,
    note: str | None = None,
    follow_up_after_hours: int = 24,
) -> Lead:
    """Mark lead email_status as DRAFT and record a traceable draft attempt."""
    try:
        lead.email_status = EmailStatus.DRAFT.value
        lead.email_error = note
        is_spam = lead.lead_category == "Spam or Irrelevant"
        lead.follow_up_needed = not is_spam
        if lead.follow_up_needed:
            lead.follow_up_due_at = datetime.now(timezone.utc) + timedelta(hours=follow_up_after_hours)
            lead.follow_up_resolved_at = None
        else:
            lead.follow_up_due_at = None
        db.add(
            EmailAttempt(
                lead_id=lead.id,
                delivery_mode="draft",
                outcome=EmailStatus.DRAFT.value,
                error_message=note,
            )
        )
        db.commit()
        db.refresh(lead)
        logger.info("lead_id=%s stage=email_delivery event=draft_saved", lead.id)
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("lead_id=%s stage=email_delivery event=database_failure_draft", lead.id)
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but recording the email draft failed."
        ) from exc


def mark_email_sending(db: Session, lead: Lead) -> Lead:
    """Atomically transition email_status to SENDING only if not already SENDING or SENT."""
    from backend.app.services.email_service import EmailDeliveryError

    try:
        result = db.execute(
            update(Lead)
            .where(
                Lead.id == lead.id,
                Lead.email_status.notin_([EmailStatus.SENT.value, EmailStatus.SENDING.value]),
            )
            .values(
                email_status=EmailStatus.SENDING.value,
                updated_at=datetime.now(timezone.utc),
            )
        )
        if result.rowcount != 1:
            db.rollback()
            raise EmailDeliveryError(
                "Concurrent or duplicate email send prevented; lead is already SENDING or SENT."
            )
        db.commit()
        db.refresh(lead)
        logger.info("lead_id=%s stage=email_delivery event=smtp_attempt_started", lead.id)
        return lead
    except EmailDeliveryError:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("lead_id=%s stage=email_delivery event=database_failure_before_smtp", lead.id)
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but updating email status to SENDING failed before SMTP delivery."
        ) from exc


def mark_email_sent(db: Session, lead: Lead) -> Lead:
    """Mark email_status as SENT and record the successful SMTP attempt."""
    try:
        lead.email_status = EmailStatus.SENT.value
        lead.email_error = None
        lead.follow_up_needed = False
        lead.follow_up_resolved_at = datetime.now(timezone.utc)
        db.add(
            EmailAttempt(
                lead_id=lead.id,
                delivery_mode="smtp",
                outcome=EmailStatus.SENT.value,
                error_message=None,
            )
        )
        db.commit()
        db.refresh(lead)
        logger.info("lead_id=%s stage=email_delivery event=smtp_attempt_result outcome=SENT", lead.id)
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("lead_id=%s stage=email_delivery event=database_failure_after_smtp outcome=UNCERTAIN", lead.id)
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved and SMTP accepted the email, but recording the final SENT status failed. "
            "Delivery outcome is uncertain; please reconcile manually before retrying."
        ) from exc


def mark_email_failed(
    db: Session,
    lead: Lead,
    error_message: str,
    follow_up_after_hours: int = 24,
) -> Lead:
    """Mark email_status as FAILED and record the sanitized attempt error."""
    try:
        lead.email_status = EmailStatus.FAILED.value
        lead.email_error = error_message
        lead.follow_up_needed = True
        lead.follow_up_due_at = datetime.now(timezone.utc) + timedelta(hours=follow_up_after_hours)
        lead.follow_up_resolved_at = None
        db.add(
            EmailAttempt(
                lead_id=lead.id,
                delivery_mode="smtp",
                outcome=EmailStatus.FAILED.value,
                error_message=error_message,
            )
        )
        db.commit()
        db.refresh(lead)
        logger.warning("lead_id=%s stage=email_delivery event=smtp_attempt_result outcome=FAILED", lead.id)
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("lead_id=%s stage=email_delivery event=database_failure_recording_failed", lead.id)
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but recording the failed email attempt failed."
        ) from exc


def mark_email_uncertain(
    db: Session,
    lead: Lead,
    error_message: str,
    follow_up_after_hours: int = 24,
) -> Lead:
    """Preserve SENDING status for uncertain post-submit SMTP outcomes and record UNCERTAIN attempt."""
    try:
        lead.email_status = EmailStatus.SENDING.value
        lead.email_error = error_message
        lead.follow_up_needed = True
        lead.follow_up_due_at = datetime.now(timezone.utc) + timedelta(hours=follow_up_after_hours)
        lead.follow_up_resolved_at = None
        db.add(
            EmailAttempt(
                lead_id=lead.id,
                delivery_mode="smtp",
                outcome="UNCERTAIN",
                error_message=error_message,
            )
        )
        db.commit()
        db.refresh(lead)
        logger.error("lead_id=%s stage=email_delivery event=smtp_attempt_result outcome=UNCERTAIN", lead.id)
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("lead_id=%s stage=email_delivery event=database_failure_recording_uncertain", lead.id)
        raise DatabaseOperationError(
            f"Lead {lead.id} was saved, but recording the uncertain email attempt failed."
        ) from exc


def record_human_approval_draft(
    db: Session,
    lead: Lead,
    subject: str,
    body: str,
    approve: bool = True,
) -> Lead:
    """Atomically persist human-reviewed email edits and set/invalidate approval unless SENDING/SENT."""
    from backend.app.services.email_service import EmailDeliveryError

    try:
        now = datetime.now(timezone.utc)
        outcome = "APPROVED" if approve else "EDITED"
        result = db.execute(
            update(Lead)
            .where(
                Lead.id == lead.id,
                Lead.email_status.notin_([EmailStatus.SENT.value, EmailStatus.SENDING.value]),
            )
            .values(
                email_subject=subject,
                email_body=body,
                email_error=None,
                email_approved=approve,
                email_approved_at=now if approve else None,
                updated_at=now,
            )
        )
        if result.rowcount != 1:
            db.rollback()
            raise EmailDeliveryError(
                "Cannot modify or approve email while status is SENDING or SENT."
            )
        db.add(
            EmailAttempt(
                lead_id=lead.id,
                delivery_mode="human_approval",
                outcome=outcome,
                error_message=None,
            )
        )
        db.commit()
        db.refresh(lead)
        logger.info("lead_id=%s stage=human_approval event=%s", lead.id, outcome.lower())
        return lead
    except EmailDeliveryError:
        raise
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("lead_id=%s stage=human_approval event=database_failure", lead.id)
        raise DatabaseOperationError(
            f"Unable to save email edits for lead {lead.id}."
        ) from exc


def update_follow_up_status(
    db: Session,
    lead: Lead,
    follow_up_needed: bool,
    follow_up_after_hours: int = 24,
) -> Lead:
    """Update the follow_up_needed reminder flag and due/resolved timestamps."""
    try:
        now = datetime.now(timezone.utc)
        lead.follow_up_needed = follow_up_needed
        if follow_up_needed:
            lead.follow_up_due_at = now + timedelta(hours=follow_up_after_hours)
            lead.follow_up_resolved_at = None
        else:
            lead.follow_up_resolved_at = now
        db.commit()
        db.refresh(lead)
        logger.info(
            "lead_id=%s stage=follow_up event=updated follow_up_needed=%s",
            lead.id,
            follow_up_needed,
        )
        return lead
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error("lead_id=%s stage=follow_up event=database_failure", lead.id)
        raise DatabaseOperationError(
            f"Unable to update follow-up status for lead {lead.id}."
        ) from exc


_SORTABLE_COLUMNS = {
    "id": Lead.id,
    "created_at": Lead.created_at,
    "priority": Lead.priority,
    "customer_name": Lead.customer_name,
    "email_status": Lead.email_status,
}


def get_leads(
    db: Session,
    limit: int = 20,
    offset: int = 0,
    priority: str | None = None,
    email_status: str | None = None,
    processing_status: str | None = None,
    follow_up_needed: bool | None = None,
    search: str | None = None,
    sort_by: str = "id",
    sort_order: str = "desc",
) -> tuple[list[Lead], int]:
    """Return a filtered, sorted, paginated list of leads plus total count."""
    try:
        stmt = select(Lead)
        count_stmt = select(func.count()).select_from(Lead)

        filters = []
        if priority:
            filters.append(Lead.priority == priority)
        if email_status:
            filters.append(Lead.email_status == email_status)
        if processing_status:
            filters.append(Lead.processing_status == processing_status)
        if follow_up_needed is not None:
            filters.append(Lead.follow_up_needed == follow_up_needed)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Lead.customer_name.ilike(pattern),
                    Lead.company_name.ilike(pattern),
                    Lead.email.ilike(pattern),
                    Lead.enquiry_description.ilike(pattern),
                )
            )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        sort_col = _SORTABLE_COLUMNS.get(sort_by, Lead.id)
        order_expr = sort_col.asc() if sort_order.lower() == "asc" else sort_col.desc()

        total = db.scalar(count_stmt) or 0
        items = list(
            db.scalars(
                stmt.order_by(order_expr).offset(offset).limit(limit)
            ).all()
        )
        return items, total
    except SQLAlchemyError as exc:
        logger.error("stage=retrieval event=database_failure")
        raise DatabaseOperationError(
            "Unable to retrieve leads due to a database error. Please retry."
        ) from exc


def get_follow_up_leads(db: Session) -> list[Lead]:
    """Return all non-spam leads currently flagged for follow-up reminders."""
    try:
        return list(
            db.scalars(
                select(Lead)
                .where(
                    Lead.follow_up_needed.is_(True),
                    or_(
                        Lead.lead_category.is_(None),
                        Lead.lead_category != "Spam or Irrelevant",
                    ),
                )
                .order_by(Lead.follow_up_due_at.asc(), Lead.updated_at.asc())
            ).all()
        )
    except SQLAlchemyError as exc:
        logger.error("stage=follow_up event=database_failure")
        raise DatabaseOperationError(
            "Unable to retrieve follow-up leads due to a database error."
        ) from exc


def get_admin_stats(db: Session, smtp_configured: bool, email_mode: str) -> dict:
    """Compute real aggregate statistics across all database records."""
    try:
        total_leads = db.scalar(select(func.count()).select_from(Lead)) or 0

        priority_rows = db.execute(
            select(Lead.priority, func.count()).group_by(Lead.priority)
        ).all()
        priority_counts = {"High": 0, "Medium": 0, "Low": 0, "Unassigned": 0}
        for prio, cnt in priority_rows:
            key = prio if prio in priority_counts else "Unassigned"
            priority_counts[key] += cnt

        email_rows = db.execute(
            select(Lead.email_status, func.count()).group_by(Lead.email_status)
        ).all()
        email_status_counts = {"DRAFT": 0, "SENT": 0, "FAILED": 0, "PENDING": 0, "SENDING": 0}
        for est, cnt in email_rows:
            email_status_counts[est] = email_status_counts.get(est, 0) + cnt

        proc_rows = db.execute(
            select(Lead.processing_status, func.count()).group_by(Lead.processing_status)
        ).all()
        processing_status_counts = {"ANALYZED": 0, "MANUAL_REVIEW": 0, "PENDING": 0, "ANALYZING": 0}
        for pst, cnt in proc_rows:
            processing_status_counts[pst] = processing_status_counts.get(pst, 0) + cnt

        svc_rows = db.execute(
            select(
                func.coalesce(Lead.requested_service, Lead.service_required),
                func.count(),
            ).group_by(func.coalesce(Lead.requested_service, Lead.service_required))
        ).all()
        service_counts = {svc: cnt for svc, cnt in svc_rows if svc}

        now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        non_spam_filter = or_(
            Lead.lead_category.is_(None),
            Lead.lead_category != "Spam or Irrelevant",
        )
        follow_ups_due = (
            db.scalar(
                select(func.count())
                .select_from(Lead)
                .where(
                    Lead.follow_up_needed.is_(True),
                    non_spam_filter,
                    or_(
                        Lead.follow_up_due_at.is_(None),
                        Lead.follow_up_due_at <= now_utc,
                    ),
                )
            )
            or 0
        )
        follow_ups_upcoming = (
            db.scalar(
                select(func.count())
                .select_from(Lead)
                .where(
                    Lead.follow_up_needed.is_(True),
                    non_spam_filter,
                    Lead.follow_up_due_at.is_not(None),
                    Lead.follow_up_due_at > now_utc,
                )
            )
            or 0
        )

        recent_leads = list(
            db.scalars(select(Lead).order_by(Lead.id.desc()).limit(5)).all()
        )

        return {
            "total_leads": total_leads,
            "priority_counts": priority_counts,
            "email_status_counts": email_status_counts,
            "processing_status_counts": processing_status_counts,
            "service_counts": service_counts,
            "follow_ups_due": follow_ups_due,
            "follow_ups_upcoming": follow_ups_upcoming,
            "smtp_configured": smtp_configured,
            "email_mode": email_mode,
            "recent_leads": recent_leads,
        }
    except SQLAlchemyError as exc:
        logger.error("stage=stats event=database_failure")
        raise DatabaseOperationError(
            "Unable to compute dashboard statistics due to a database error."
        ) from exc


def get_lead_by_id(db: Session, lead_id: int) -> Lead | None:
    """Return a single lead by primary key ID, or None if not found."""
    try:
        return db.get(Lead, lead_id)
    except SQLAlchemyError as exc:
        logger.error("lead_id=%s stage=retrieval event=database_failure", lead_id)
        raise DatabaseOperationError(
            "Unable to retrieve lead due to a database error. Please retry."
        ) from exc


def get_email_attempts_for_lead(db: Session, lead_id: int) -> list[EmailAttempt]:
    """Return all recorded email attempts for a given lead ordered chronologically."""
    try:
        return list(
            db.scalars(
                select(EmailAttempt)
                .where(EmailAttempt.lead_id == lead_id)
                .order_by(EmailAttempt.id.asc())
            ).all()
        )
    except SQLAlchemyError as exc:
        logger.error("lead_id=%s stage=email_attempts event=database_failure", lead_id)
        raise DatabaseOperationError(
            "Unable to retrieve email attempt history due to a database error. Please retry."
        ) from exc


def find_interrupted_leads(db: Session, stale_after_minutes: int = 10) -> list[Lead]:
    """Identify leads stuck in PENDING, ANALYZING, or SENDING past the stale threshold."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=stale_after_minutes)
    try:
        return list(
            db.scalars(
                select(Lead)
                .where(
                    or_(
                        Lead.processing_status.in_(
                            [ProcessingStatus.PENDING.value, ProcessingStatus.ANALYZING.value]
                        ),
                        Lead.email_status == EmailStatus.SENDING.value,
                    ),
                    Lead.updated_at <= cutoff,
                )
                .order_by(Lead.updated_at.asc())
            ).all()
        )
    except SQLAlchemyError as exc:
        logger.error("stage=recovery_inspection event=database_failure")
        raise DatabaseOperationError(
            "Unable to inspect interrupted leads due to a database error."
        ) from exc
