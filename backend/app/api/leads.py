"""FastAPI routes for lead submission, workflow execution, approval, follow-ups, and retrieval."""

import time

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.core.config import Settings, settings as default_settings
from backend.app.core.database import get_db
from backend.app.schemas.lead import (
    EmailApprovalRequest,
    EmailAttemptResponse,
    FollowUpUpdateRequest,
    LeadCreate,
    LeadListResponse,
    LeadResponse,
)
from backend.app.services.ai_service import LeadAnalyzerFn, SleepFn, get_lead_analyzer
from backend.app.services.email_service import EmailDeliveryError, EmailSenderFn, get_email_sender
from backend.app.services.lead_service import (
    DatabaseOperationError,
    DuplicateLeadError,
    find_interrupted_leads,
    get_email_attempts_for_lead,
    get_follow_up_leads,
    get_lead_by_id,
    get_leads,
    update_follow_up_status,
)
from backend.app.services.workflow_service import (
    approve_lead_email,
    process_lead_submission,
    retry_lead_processing,
)

router = APIRouter(prefix="/api/leads", tags=["Leads"])


def get_app_settings() -> Settings:
    """FastAPI dependency returning application settings (overridable in tests)."""
    return default_settings


def get_sleep_fn() -> SleepFn:
    """FastAPI dependency returning sleep callable (overridable in tests)."""
    return time.sleep


@router.post(
    "",
    response_model=LeadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new business lead and run the full automated workflow",
)
def submit_lead(
    payload: LeadCreate,
    db: Session = Depends(get_db),
    analyzer: LeadAnalyzerFn = Depends(get_lead_analyzer),
    email_sender: EmailSenderFn = Depends(get_email_sender),
    app_settings: Settings = Depends(get_app_settings),
    sleep_fn: SleepFn = Depends(get_sleep_fn),
) -> LeadResponse:
    """Validate, persist, analyse with AI, and generate/deliver follow-up email."""
    try:
        lead = process_lead_submission(
            db=db,
            payload=payload,
            analyzer=analyzer,
            email_sender=email_sender,
            app_settings=app_settings,
            sleep_fn=sleep_fn,
        )
        return LeadResponse.model_validate(lead)
    except DuplicateLeadError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=exc.message,
        ) from exc
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.get(
    "",
    response_model=LeadListResponse,
    status_code=status.HTTP_200_OK,
    summary="List stored leads with optional filters (local development only)",
)
def list_leads(
    limit: int = Query(default=20, ge=1, le=100, description="Maximum records to return."),
    offset: int = Query(default=0, ge=0, description="Number of records to skip."),
    priority: str | None = Query(default=None, description="Filter by High, Medium, or Low."),
    email_status: str | None = Query(default=None, description="Filter by email status."),
    processing_status: str | None = Query(default=None, description="Filter by AI status."),
    follow_up_needed: bool | None = Query(default=None, description="Filter by follow-up flag."),
    search: str | None = Query(default=None, description="Search name, company, email, or enquiry."),
    db: Session = Depends(get_db),
) -> LeadListResponse:
    """Return filtered, paginated stored leads (local development only)."""
    try:
        items, total = get_leads(
            db,
            limit=limit,
            offset=offset,
            priority=priority,
            email_status=email_status,
            processing_status=processing_status,
            follow_up_needed=follow_up_needed,
            search=search,
        )
        return LeadListResponse(
            items=[LeadResponse.model_validate(item) for item in items],
            total=total,
            limit=limit,
            offset=offset,
        )
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.get(
    "/follow-ups",
    response_model=list[LeadResponse],
    status_code=status.HTTP_200_OK,
    summary="List leads flagged for follow-up reminders (local development only)",
)
def list_follow_ups(db: Session = Depends(get_db)) -> list[LeadResponse]:
    """Return leads currently requiring human follow-up."""
    try:
        leads = get_follow_up_leads(db)
        return [LeadResponse.model_validate(lead) for lead in leads]
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.get(
    "/interrupted",
    response_model=list[LeadResponse],
    status_code=status.HTTP_200_OK,
    summary="Identify stale or interrupted leads for manual reconciliation (local development only)",
)
def list_interrupted_leads(
    stale_after_minutes: int = Query(
        default=10,
        ge=1,
        le=10080,
        description="Minimum minutes since last update to consider a lead interrupted.",
    ),
    db: Session = Depends(get_db),
) -> list[LeadResponse]:
    """Return leads stuck in PENDING, ANALYZING, or SENDING for safe manual review."""
    try:
        leads = find_interrupted_leads(db, stale_after_minutes=stale_after_minutes)
        return [LeadResponse.model_validate(lead) for lead in leads]
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.get(
    "/{lead_id}",
    response_model=LeadResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a single lead by ID (local development only)",
)
def retrieve_lead(lead_id: int, db: Session = Depends(get_db)) -> LeadResponse:
    """Return a single stored lead by ID, or HTTP 404 if not found (local development only)."""
    try:
        lead = get_lead_by_id(db, lead_id)
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc

    if lead is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead with ID {lead_id} was not found.",
        )
    return LeadResponse.model_validate(lead)


@router.get(
    "/{lead_id}/email-attempts",
    response_model=list[EmailAttemptResponse],
    status_code=status.HTTP_200_OK,
    summary="List email delivery attempts for a lead (local development only)",
)
def list_lead_email_attempts(
    lead_id: int,
    db: Session = Depends(get_db),
) -> list[EmailAttemptResponse]:
    """Return chronological email draft/delivery attempt history for a lead."""
    try:
        lead = get_lead_by_id(db, lead_id)
        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lead with ID {lead_id} was not found.",
            )
        attempts = get_email_attempts_for_lead(db, lead_id)
        return [EmailAttemptResponse.model_validate(attempt) for attempt in attempts]
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.post(
    "/{lead_id}/approve-email",
    response_model=LeadResponse,
    status_code=status.HTTP_200_OK,
    summary="Review, optionally edit, and approve a lead's generated email (local development only)",
)
def approve_email_endpoint(
    lead_id: int,
    approval: EmailApprovalRequest,
    db: Session = Depends(get_db),
    email_sender: EmailSenderFn = Depends(get_email_sender),
) -> LeadResponse:
    """Approve a generated email draft and optionally send it via SMTP."""
    try:
        lead = get_lead_by_id(db, lead_id)
        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lead with ID {lead_id} was not found.",
            )
        updated = approve_lead_email(db, lead, approval, email_sender=email_sender)
        return LeadResponse.model_validate(updated)
    except EmailDeliveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.user_message,
        ) from exc
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.post(
    "/{lead_id}/follow-up",
    response_model=LeadResponse,
    status_code=status.HTTP_200_OK,
    summary="Flag or resolve a lead's follow-up reminder (local development only)",
)
def update_follow_up_endpoint(
    lead_id: int,
    payload: FollowUpUpdateRequest,
    db: Session = Depends(get_db),
) -> LeadResponse:
    """Update the follow_up_needed flag on a lead."""
    try:
        lead = get_lead_by_id(db, lead_id)
        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lead with ID {lead_id} was not found.",
            )
        updated = update_follow_up_status(db, lead, payload.follow_up_needed)
        return LeadResponse.model_validate(updated)
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.post(
    "/{lead_id}/retry",
    response_model=LeadResponse,
    status_code=status.HTTP_200_OK,
    summary="Manually retry failed AI analysis or failed email delivery (local development only)",
)
def retry_lead_endpoint(
    lead_id: int,
    db: Session = Depends(get_db),
    analyzer: LeadAnalyzerFn = Depends(get_lead_analyzer),
    email_sender: EmailSenderFn = Depends(get_email_sender),
    app_settings: Settings = Depends(get_app_settings),
    sleep_fn: SleepFn = Depends(get_sleep_fn),
) -> LeadResponse:
    """Retry MANUAL_REVIEW AI analysis or FAILED email delivery safely."""
    try:
        lead = get_lead_by_id(db, lead_id)
        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lead with ID {lead_id} was not found.",
            )
        updated = retry_lead_processing(
            db=db,
            lead=lead,
            analyzer=analyzer,
            email_sender=email_sender,
            app_settings=app_settings,
            sleep_fn=sleep_fn,
        )
        return LeadResponse.model_validate(updated)
    except EmailDeliveryError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.user_message,
        ) from exc
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc
