"""Protected administrative FastAPI routes for operator CRM, email approval, and monitoring."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.api.leads import get_sleep_fn
from backend.app.core.auth import get_app_settings, require_admin_token
from backend.app.core.config import Settings
from backend.app.core.constants import EmailStatus
from backend.app.core.database import get_db
from backend.app.schemas.lead import (
    AdminStatsResponse,
    EmailApprovalRequest,
    EmailAttemptResponse,
    FollowUpUpdateRequest,
    LeadListResponse,
    LeadResponse,
)
from backend.app.services.ai_service import LeadAnalyzerFn, SleepFn, get_lead_analyzer
from backend.app.services.email_service import (
    EmailDeliveryError,
    EmailSenderFn,
    _validate_smtp_settings,
    get_email_sender,
)
from backend.app.services.lead_service import (
    DatabaseOperationError,
    find_interrupted_leads,
    get_admin_stats,
    get_email_attempts_for_lead,
    get_follow_up_leads,
    get_lead_by_id,
    get_leads,
    update_follow_up_status,
)
from backend.app.services.workflow_service import approve_lead_email, retry_lead_processing

router = APIRouter(
    prefix="/api/admin",
    tags=["Admin Workspace"],
    dependencies=[Depends(require_admin_token)],
)


def _is_smtp_configured(app_settings: Settings) -> bool:
    """Return True if SMTP settings pass validation without exposing credentials."""
    try:
        _validate_smtp_settings(app_settings)
        return True
    except EmailDeliveryError:
        return False


@router.post("/auth/verify", status_code=status.HTTP_200_OK)
def verify_admin_session() -> dict[str, bool]:
    """Verify that the provided operator token is valid."""
    return {"authenticated": True}


@router.get("/stats", response_model=AdminStatsResponse, status_code=status.HTTP_200_OK)
def admin_stats(
    db: Session = Depends(get_db),
    app_settings: Settings = Depends(get_app_settings),
) -> AdminStatsResponse:
    """Return real aggregate database statistics for the admin overview."""
    try:
        raw = get_admin_stats(
            db,
            smtp_configured=_is_smtp_configured(app_settings),
            email_mode=app_settings.email_mode,
        )
        raw["recent_leads"] = [LeadResponse.model_validate(item) for item in raw["recent_leads"]]
        return AdminStatsResponse(**raw)
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.get("/leads", response_model=LeadListResponse, status_code=status.HTTP_200_OK)
def admin_list_leads(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    priority: str | None = Query(default=None),
    email_status: str | None = Query(default=None),
    processing_status: str | None = Query(default=None),
    follow_up_needed: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="id"),
    sort_order: str = Query(default="desc"),
    db: Session = Depends(get_db),
) -> LeadListResponse:
    """Return filtered, sorted, paginated leads for the operator workspace."""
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
            sort_by=sort_by,
            sort_order=sort_order,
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


@router.get("/follow-ups", response_model=list[LeadResponse], status_code=status.HTTP_200_OK)
def admin_follow_ups(db: Session = Depends(get_db)) -> list[LeadResponse]:
    """Return non-spam leads flagged for human follow-up reminders."""
    try:
        leads = get_follow_up_leads(db)
        return [LeadResponse.model_validate(lead) for lead in leads]
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.get("/interrupted", response_model=list[LeadResponse], status_code=status.HTTP_200_OK)
def admin_interrupted_leads(
    stale_after_minutes: int = Query(default=10, ge=1, le=10080),
    db: Session = Depends(get_db),
) -> list[LeadResponse]:
    """Return leads stuck in PENDING, ANALYZING, or SENDING for manual reconciliation."""
    try:
        leads = find_interrupted_leads(db, stale_after_minutes=stale_after_minutes)
        return [LeadResponse.model_validate(lead) for lead in leads]
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.get("/leads/{lead_id}", response_model=LeadResponse, status_code=status.HTTP_200_OK)
def admin_retrieve_lead(lead_id: int, db: Session = Depends(get_db)) -> LeadResponse:
    """Return full lead details for the operator workspace."""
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
    "/leads/{lead_id}/email-attempts",
    response_model=list[EmailAttemptResponse],
    status_code=status.HTTP_200_OK,
)
def admin_lead_email_attempts(
    lead_id: int,
    db: Session = Depends(get_db),
) -> list[EmailAttemptResponse]:
    """Return chronological email attempt history for a lead."""
    try:
        lead = get_lead_by_id(db, lead_id)
        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lead with ID {lead_id} was not found.",
            )
        attempts = get_email_attempts_for_lead(db, lead_id)
        return [EmailAttemptResponse.model_validate(a) for a in attempts]
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.post(
    "/leads/{lead_id}/approve-email",
    response_model=LeadResponse,
    status_code=status.HTTP_200_OK,
)
def admin_approve_email(
    lead_id: int,
    approval: EmailApprovalRequest,
    db: Session = Depends(get_db),
    email_sender: EmailSenderFn = Depends(get_email_sender),
    app_settings: Settings = Depends(get_app_settings),
) -> LeadResponse:
    """Review, edit, approve, or send a lead's generated email."""
    try:
        lead = get_lead_by_id(db, lead_id)
        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lead with ID {lead_id} was not found.",
            )
        if lead.email_status in (EmailStatus.SENT.value, EmailStatus.SENDING.value):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot modify or resend email while status is {lead.email_status}.",
            )
        updated = approve_lead_email(
            db,
            lead,
            approval,
            email_sender=email_sender,
            app_settings=app_settings,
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


@router.post(
    "/leads/{lead_id}/follow-up",
    response_model=LeadResponse,
    status_code=status.HTTP_200_OK,
)
def admin_update_follow_up(
    lead_id: int,
    payload: FollowUpUpdateRequest,
    db: Session = Depends(get_db),
    app_settings: Settings = Depends(get_app_settings),
) -> LeadResponse:
    """Flag or resolve a lead's follow-up reminder."""
    try:
        lead = get_lead_by_id(db, lead_id)
        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lead with ID {lead_id} was not found.",
            )
        updated = update_follow_up_status(
            db,
            lead,
            payload.follow_up_needed,
            follow_up_after_hours=app_settings.follow_up_after_hours,
        )
        return LeadResponse.model_validate(updated)
    except DatabaseOperationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc


@router.post(
    "/leads/{lead_id}/retry",
    response_model=LeadResponse,
    status_code=status.HTTP_200_OK,
)
def admin_retry_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    analyzer: LeadAnalyzerFn = Depends(get_lead_analyzer),
    email_sender: EmailSenderFn = Depends(get_email_sender),
    app_settings: Settings = Depends(get_app_settings),
    sleep_fn: SleepFn = Depends(get_sleep_fn),
) -> LeadResponse:
    """Safely retry MANUAL_REVIEW AI analysis or approved FAILED email delivery."""
    try:
        lead = get_lead_by_id(db, lead_id)
        if lead is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lead with ID {lead_id} was not found.",
            )
        if lead.email_status == EmailStatus.SENDING.value:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Lead email is in uncertain SENDING state; manual reconciliation "
                    "is required before retrying."
                ),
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
