"""FastAPI routes for lead submission and local-development lead retrieval."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.schemas.lead import LeadCreate, LeadListResponse, LeadResponse
from backend.app.services.lead_service import (
    DatabaseOperationError,
    DuplicateLeadError,
    create_lead,
    get_lead_by_id,
    get_leads,
)

router = APIRouter(prefix="/api/leads", tags=["Leads"])


@router.post(
    "",
    response_model=LeadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new business lead",
)
def submit_lead(payload: LeadCreate, db: Session = Depends(get_db)) -> LeadResponse:
    """Validate and store a new incoming lead.

    Phase 2 persists the original lead with PENDING processing and email statuses.
    AI analysis (Phase 3) and email delivery (Phase 4) are not executed yet.
    """
    try:
        lead = create_lead(db, payload)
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
    summary="List stored leads (local development only)",
)
def list_leads(
    limit: int = Query(default=20, ge=1, le=100, description="Maximum records to return."),
    offset: int = Query(default=0, ge=0, description="Number of records to skip."),
    db: Session = Depends(get_db),
) -> LeadListResponse:
    """Return paginated stored leads.

    Security Note: Intended for local development and internal testing only;
    do not expose publicly without authentication and access controls.
    """
    try:
        items, total = get_leads(db, limit=limit, offset=offset)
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
    "/{lead_id}",
    response_model=LeadResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a single lead by ID (local development only)",
)
def retrieve_lead(lead_id: int, db: Session = Depends(get_db)) -> LeadResponse:
    """Return a single stored lead by ID, or HTTP 404 if not found.

    Security Note: Intended for local development and internal testing only;
    do not expose publicly without authentication and access controls.
    """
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
