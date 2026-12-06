"""End-to-end workflow orchestrator connecting validation, DB, AI analysis, and email delivery."""

from sqlalchemy.orm import Session

from backend.app.core.config import Settings, settings as default_settings
from backend.app.core.constants import LeadCategory
from backend.app.models.lead import Lead
from backend.app.schemas.lead import LeadCreate
from backend.app.services.ai_service import AIAnalysisError, LeadAnalyzerFn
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


def process_lead_submission(
    db: Session,
    payload: LeadCreate,
    analyzer: LeadAnalyzerFn,
    email_sender: EmailSenderFn,
    app_settings: Settings = default_settings,
) -> Lead:
    """Execute the complete automated lead workflow using short DB transactions.

    Stages:
    1-3. Input validation (Pydantic), duplicate check, and initial DB commit (PENDING).
    4-5. Transition to ANALYZING, call Gemini outside DB lock, save ANALYZED or MANUAL_REVIEW.
    6-7. Generate personalised email, save subject/body, deliver via SMTP or save DRAFT.
    8.   Record final email_status and EmailAttempt history, return persisted Lead.
    """
    # Stages 1-3: Duplicate detection & initial persistence
    lead = create_lead(db, payload)

    # Stages 4-5: AI Analysis (short transaction before/after network call)
    lead = mark_lead_analyzing(db, lead)
    try:
        analysis = analyzer(
            lead.company_name,
            lead.service_required,
            lead.enquiry_description,
        )
    except AIAnalysisError as exc:
        lead = mark_lead_manual_review(db, lead, exc.user_message)
    else:
        lead = save_lead_analysis(db, lead, analysis)

    # Stage 6: Deterministic email generation
    try:
        generated = generate_acknowledgement_email(lead, app_settings=app_settings)
    except EmailDeliveryError as exc:
        return mark_email_failed(db, lead, exc.user_message)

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
        return mark_email_draft(db, lead, note=note)

    # SMTP mode: mark SENDING before network call, never hold DB lock during SMTP
    lead = mark_email_sending(db, lead)
    try:
        email_sender(lead.email, generated.subject, generated.body)
    except EmailDeliveryError as exc:
        return mark_email_failed(db, lead, exc.user_message)

    return mark_email_sent(db, lead)
