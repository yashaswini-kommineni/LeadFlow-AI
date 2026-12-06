"""End-to-end workflow orchestrator connecting validation, DB, AI retries, and email delivery."""

import time

from sqlalchemy.orm import Session

from backend.app.core.config import Settings, settings as default_settings
from backend.app.core.constants import LeadCategory
from backend.app.core.logging_config import get_logger
from backend.app.models.lead import Lead
from backend.app.schemas.lead import LeadCreate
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
)
from backend.app.services.lead_service import (
    create_lead,
    mark_email_draft,
    mark_email_failed,
    mark_email_sending,
    mark_email_sent,
    mark_lead_analyzing,
    mark_lead_manual_review,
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
        lead = mark_email_draft(db, lead, note=note)
        logger.info(
            "lead_id=%s stage=workflow event=completed processing_status=%s email_status=%s",
            lead.id,
            lead.processing_status,
            lead.email_status,
        )
        return lead

    # SMTP mode: mark SENDING before network call; allow at most 1 pre-submit retry
    lead = mark_email_sending(db, lead)
    for attempt in range(1, EMAIL_PRE_SUBMIT_MAX_ATTEMPTS + 1):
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
            lead = mark_email_failed(db, lead, exc.user_message)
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
