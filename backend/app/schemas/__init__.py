"""Pydantic request and response schemas package."""

from backend.app.schemas.lead import (
    EmailApprovalRequest,
    EmailAttemptResponse,
    FollowUpUpdateRequest,
    LeadCreate,
    LeadListResponse,
    LeadResponse,
)

__all__ = [
    "LeadCreate",
    "LeadResponse",
    "LeadListResponse",
    "EmailAttemptResponse",
    "EmailApprovalRequest",
    "FollowUpUpdateRequest",
]
