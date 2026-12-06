"""End-to-end workflow orchestrator connecting validation, DB, AI retries, and email delivery."""

import time

from sqlalchemy.orm import Session

from backend.app.core.config import Settings, settings as default_settings
from backend.app.core.constants import EmailStatus, LeadCategory, ProcessingStatus
from backend.app.core.logging_config import get_logger
from backend.app.models.lead import Lead
from backend.app.schemas.lead import EmailApprovalRequest, LeadCreate
from backend.app.services.ai_service import (
    AIAnalysisError,
    LeadAnalyzerFn,
    SleepFn,
    run_ai_with_retries,
)
from backend.app.services.email_service import (
    EmailDeliveryError,
    EmailSenderFn,
    generate_acknowledgement_email,
    sanitize_header_value,
)
from backend.app.services.lead_service import (
    create_lead,
    mark_email_draft,
    mark_email_failed,
    mark_email_sending,
    mark_email_sent,
    mark_email_uncertain,
    mark_lead_analyzing,
    mark_lead_manual_review,
    record_human_approval_draft,
    save_generated_email,
    save_lead_analysis,
)

logger = get_logger("workflow_service")

EMAIL_PRE_SUBMIT_MAX_ATTEMPTS = 2


def process_lead_submission(
    db: Session,
    payload: LeadCreate,
    analyzer: LeadAnalyzerFn,
    email_sender: EmailSenderFn,
    app_settings: Settings = default_settings,
    sleep_fn: SleepFn = time.sleep,
) -> Lead:
    """Execute the complete automated lead workflow using short DB transactions."""
    # Stages 1-3: Duplicate detection & initial persistence
    lead = create_lead(db, payload)

    # Stages 4-5: AI Analysis with bounded retries for transient errors only
    lead = mark_lead_analyzing(db, lead)
    logger.info("lead_id=%s stage=ai_analysis event=started", lead.id)
    try:
        analysis, retry_count = run_ai_with_retries(
            analyzer=analyzer,
            company_name=lead.company_name,
            service_required=lead.service_required,
            enquiry_description=lead.enquiry_description,
            app_settings=app_settings,
            sleep_fn=sleep_fn,
            lead_id=lead.id,
        )
    except AIAnalysisError as exc:
        lead = mark_lead_manual_review(
            db,
            lead,
            exc.user_message,
            retry_count=exc.retry_count,
        )
    else:
        lead = save_lead_analysis(db, lead, analysis, retry_count=retry_count)

    # Stage 6: Deterministic email generation
    try:
        generated = generate_acknowledgement_email(lead, app_settings=app_settings)
    except EmailDeliveryError as exc:
        lead = mark_email_failed(db, lead, exc.user_message)
        logger.info(
            "lead_id=%s stage=workflow event=completed processing_status=%s email_status=%s",
            lead.id,
            lead.processing_status,
            lead.email_status,
        )
        return lead

    lead = save_generated_email(db, lead, generated.subject, generated.body)

    # Stage 7-8: Draft mode or Spam/Irrelevant safety vs SMTP delivery
    mode = app_settings.email_mode.strip().lower()
    is_spam = lead.lead_category == LeadCategory.SPAM_OR_IRRELEVANT.value

    if mode != "smtp" or is_spam:
        note = (
            "Held as draft for manual review (spam/irrelevant classification)."
            if is_spam and mode == "smtp"
            else None
        )
        lead = mark_email_draft(
            db,
            lead,
            note=note,
            follow_up_after_hours=app_settings.follow_up_after_hours,
        )
        logger.info(
            "lead_id=%s stage=workflow event=completed processing_status=%s email_status=%s",
            lead.id,
            lead.processing_status,
            lead.email_status,
        )
        return lead

    # SMTP mode: atomically claim SENDING before each attempt; allow at most 1 pre-submit retry
    for attempt in range(1, EMAIL_PRE_SUBMIT_MAX_ATTEMPTS + 1):
        lead = mark_email_sending(db, lead)
        try:
            email_sender(lead.email, generated.subject, generated.body)
            lead = mark_email_sent(db, lead)
            logger.info(
                "lead_id=%s stage=workflow event=completed processing_status=%s email_status=%s",
                lead.id,
                lead.processing_status,
                lead.email_status,
            )
            return lead
        except EmailDeliveryError as exc:
            if exc.uncertain:
                lead = mark_email_uncertain(
                    db,
                    lead,
                    exc.user_message,
                    follow_up_after_hours=app_settings.follow_up_after_hours,
                )
                logger.error(
                    "lead_id=%s stage=workflow event=completed processing_status=%s email_status=%s outcome=UNCERTAIN",
                    lead.id,
                    lead.processing_status,
                    lead.email_status,
                )
                return lead
            lead = mark_email_failed(
                db,
                lead,
                exc.user_message,
                follow_up_after_hours=app_settings.follow_up_after_hours,
            )
            if not exc.retryable or attempt >= EMAIL_PRE_SUBMIT_MAX_ATTEMPTS:
                logger.info(
                    "lead_id=%s stage=workflow event=completed processing_status=%s email_status=%s",
                    lead.id,
                    lead.processing_status,
                    lead.email_status,
                )
                return lead
            logger.warning(
                "lead_id=%s stage=email_delivery event=pre_submit_retry_scheduled attempt=%s",
                lead.id,
                attempt,
            )

    return lead


def approve_lead_email(
    db: Session,
    lead: Lead,
    approval: EmailApprovalRequest,
    email_sender: EmailSenderFn,
    app_settings: Settings = default_settings,
) -> Lead:
    """Apply human-reviewed email edits, manage approval state, and optionally send via SMTP."""
    if lead.email_status == EmailStatus.SENDING.value:
        raise EmailDeliveryError(
            "Cannot approve or send while email delivery is in uncertain SENDING state."
        )
    if lead.email_status == EmailStatus.SENT.value:
        raise EmailDeliveryError("Email has already been sent for this lead.")

    raw_subject = approval.subject if approval.subject is not None else (lead.email_subject or "")
    raw_body = approval.body if approval.body is not None else (lead.email_body or "")

    clean_subject = sanitize_header_value(raw_subject, "subject")
    if not raw_body.strip():
        raise EmailDeliveryError("Email failed: body cannot be empty.")

    content_changed = (
        clean_subject != (lead.email_subject or "")
        or raw_body != (lead.email_body or "")
    )

    if approval.send_immediately:
        # Sending requires either explicit approval in this request OR prior unedited approval
        if not approval.approve or (content_changed and not approval.approve):
            raise EmailDeliveryError(
                "Email must be explicitly approved before sending."
            )
        if not lead.email_approved and not approval.approve:
            raise EmailDeliveryError("Email must be explicitly approved before sending.")

    if content_changed or approval.approve:
        lead = record_human_approval_draft(
            db,
            lead,
            clean_subject,
            raw_body,
            approve=approval.approve,
        )

    if not approval.send_immediately:
        return lead

    if not lead.email_approved:
        raise EmailDeliveryError("Email must be explicitly approved before sending.")

    lead = mark_email_sending(db, lead)
    try:
        email_sender(lead.email, clean_subject, raw_body)
    except EmailDeliveryError as exc:
        if exc.uncertain:
            return mark_email_uncertain(
                db,
                lead,
                exc.user_message,
                follow_up_after_hours=app_settings.follow_up_after_hours,
            )
        return mark_email_failed(
            db,
            lead,
            exc.user_message,
            follow_up_after_hours=app_settings.follow_up_after_hours,
        )
    return mark_email_sent(db, lead)


def retry_lead_processing(
    db: Session,
    lead: Lead,
    analyzer: LeadAnalyzerFn,
    email_sender: EmailSenderFn,
    app_settings: Settings = default_settings,
    sleep_fn: SleepFn = time.sleep,
) -> Lead:
    """Safely retry failed AI analysis (MANUAL_REVIEW) or approved failed email delivery (FAILED)."""
    if lead.email_status == EmailStatus.SENDING.value:
        raise EmailDeliveryError(
            "Lead email is in uncertain SENDING state; manual reconciliation is required before retrying."
        )
    if lead.email_status == EmailStatus.SENT.value and lead.processing_status == ProcessingStatus.ANALYZED.value:
        return lead

    if lead.processing_status == ProcessingStatus.MANUAL_REVIEW.value:
        lead = mark_lead_analyzing(db, lead)
        try:
            analysis, retries = run_ai_with_retries(
                analyzer=analyzer,
                company_name=lead.company_name,
                service_required=lead.service_required,
                enquiry_description=lead.enquiry_description,
                app_settings=app_settings,
                sleep_fn=sleep_fn,
                lead_id=lead.id,
            )
            lead = save_lead_analysis(db, lead, analysis, retry_count=lead.retry_count + retries)
        except AIAnalysisError as exc:
            lead = mark_lead_manual_review(
                db,
                lead,
                exc.user_message,
                retry_count=lead.retry_count + exc.retry_count,
            )

        generated = generate_acknowledgement_email(lead, app_settings=app_settings)
        lead = save_generated_email(db, lead, generated.subject, generated.body)
        if lead.email_status != EmailStatus.SENT.value:
            # Regenerating email invalidates any prior approval
            lead = record_human_approval_draft(
                db,
                lead,
                generated.subject,
                generated.body,
                approve=False,
            )
            lead = mark_email_draft(
                db,
                lead,
                follow_up_after_hours=app_settings.follow_up_after_hours,
            )
        return lead

    if lead.email_status == EmailStatus.FAILED.value:
        if not lead.email_approved:
            raise EmailDeliveryError(
                "Failed email must be reviewed and approved before retrying SMTP delivery."
            )
        if not lead.email_subject or not lead.email_body:
            raise EmailDeliveryError("Email subject and body are required before retrying.")
        lead = mark_email_sending(db, lead)
        try:
            email_sender(lead.email, lead.email_subject, lead.email_body)
        except EmailDeliveryError as exc:
            if exc.uncertain:
                return mark_email_uncertain(
                    db,
                    lead,
                    exc.user_message,
                    follow_up_after_hours=app_settings.follow_up_after_hours,
                )
            return mark_email_failed(
                db,
                lead,
                exc.user_message,
                follow_up_after_hours=app_settings.follow_up_after_hours,
            )
        return mark_email_sent(db, lead)

    return lead
