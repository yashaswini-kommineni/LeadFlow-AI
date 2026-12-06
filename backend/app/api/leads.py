"""Public FastAPI route for customer enquiry submission."""

import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.auth import get_app_settings
from backend.app.core.config import Settings
from backend.app.core.database import get_db
from backend.app.schemas.lead import LeadCreate, PublicLeadAckResponse
from backend.app.services.ai_service import LeadAnalyzerFn, SleepFn, get_lead_analyzer
from backend.app.services.email_service import EmailSenderFn, get_email_sender
from backend.app.services.lead_service import DatabaseOperationError, DuplicateLeadError
from backend.app.services.workflow_service import process_lead_submission

router = APIRouter(prefix="/api/leads", tags=["Public Enquiries"])


def get_sleep_fn() -> SleepFn:
    """FastAPI dependency returning sleep callable (overridable in tests)."""
    return time.sleep


@router.post(
    "",
    response_model=PublicLeadAckResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new customer business enquiry",
)
def submit_lead(
    payload: LeadCreate,
    db: Session = Depends(get_db),
    analyzer: LeadAnalyzerFn = Depends(get_lead_analyzer),
    email_sender: EmailSenderFn = Depends(get_email_sender),
    app_settings: Settings = Depends(get_app_settings),
    sleep_fn: SleepFn = Depends(get_sleep_fn),
) -> PublicLeadAckResponse:
    """Validate, persist, and process a customer enquiry.

    Returns only a minimal public acknowledgement without exposing internal
    AI priority, category, or draft email content.
    """
    try:
        lead = process_lead_submission(
            db=db,
            payload=payload,
            analyzer=analyzer,
            email_sender=email_sender,
            app_settings=app_settings,
            sleep_fn=sleep_fn,
        )
        return PublicLeadAckResponse(
            id=lead.id,
            message=(
                f"Thank you, {lead.customer_name}. Your enquiry has been received "
                "and logged for our team to review."
            ),
            submitted_at=lead.created_at,
        )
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
