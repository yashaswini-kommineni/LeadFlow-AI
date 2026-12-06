"""Pydantic validation and response schemas for lead capture and retrieval."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from backend.app.core.constants import ServiceCategory


class LeadCreate(BaseModel):
    """Input validation schema for incoming customer lead submissions."""

    customer_name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Full name of the prospective customer.",
    )
    email: EmailStr = Field(
        ...,
        max_length=254,
        description="Valid business or personal email address.",
    )
    company_name: str = Field(
        ...,
        min_length=1,
        max_length=150,
        description="Name of the customer's company or organisation.",
    )
    service_required: ServiceCategory = Field(
        ...,
        description="Requested service category from the supported list.",
    )
    enquiry_description: str = Field(
        ...,
        min_length=1,
        max_length=5000,
        description="Customer's enquiry text (preserved exactly as submitted).",
    )

    @field_validator("customer_name", "company_name", mode="before")
    @classmethod
    def strip_and_require_non_empty(cls, value: object, info) -> str:
        """Reject non-string, empty, or whitespace-only values and trim outer spaces."""
        if not isinstance(value, str):
            raise ValueError(f"{info.field_name} must be a valid text string.")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError(f"{info.field_name} cannot be empty or whitespace-only.")
        return cleaned

    @field_validator("enquiry_description", mode="before")
    @classmethod
    def validate_enquiry_preserve_original(cls, value: object) -> str:
        """Reject empty/whitespace-only enquiries while preserving exact original text."""
        if not isinstance(value, str):
            raise ValueError("enquiry_description must be a valid text string.")
        if not value.strip():
            raise ValueError("enquiry_description cannot be empty or whitespace-only.")
        return value


class PublicLeadAckResponse(BaseModel):
    """Minimal public acknowledgement returned to customers (hides internal AI/drafts)."""

    id: int
    message: str
    submitted_at: datetime


class LeadResponse(BaseModel):
    """Full administrative API response schema for a single lead."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_name: str
    email: str
    company_name: str
    service_required: str
    enquiry_description: str
    requested_service: str | None = None
    lead_category: str | None = None
    priority: str | None = None
    priority_reason: str | None = None
    primary_requirements: list[str] | None = None
    summary: str | None = None
    processing_status: str
    email_status: str
    email_subject: str | None = None
    email_body: str | None = None
    email_approved: bool = False
    email_approved_at: datetime | None = None
    follow_up_needed: bool = False
    follow_up_due_at: datetime | None = None
    follow_up_resolved_at: datetime | None = None
    processing_error: str | None = None
    email_error: str | None = None
    retry_count: int
    created_at: datetime
    updated_at: datetime


class EmailApprovalRequest(BaseModel):
    """Payload for human review, editing, and explicit approval of a generated email."""

    subject: str | None = Field(default=None, min_length=1, max_length=255)
    body: str | None = Field(default=None, min_length=1, max_length=10000)
    approve: bool = Field(
        default=True,
        description="Explicitly approve draft. Setting false saves edits and invalidates prior approval.",
    )
    send_immediately: bool = Field(
        default=False,
        description="If true, attempt SMTP delivery (requires approved email).",
    )


class FollowUpUpdateRequest(BaseModel):
    """Payload for toggling or resolving a lead's follow-up reminder flag."""

    follow_up_needed: bool


class AdminStatsResponse(BaseModel):
    """Aggregate database statistics for the administrative overview dashboard."""

    total_leads: int
    priority_counts: dict[str, int]
    email_status_counts: dict[str, int]
    processing_status_counts: dict[str, int]
    service_counts: dict[str, int]
    follow_ups_due: int
    follow_ups_upcoming: int = 0
    smtp_configured: bool
    email_mode: str
    recent_leads: list[LeadResponse]


class EmailAttemptResponse(BaseModel):
    """Read-only API schema for an email delivery or draft attempt."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    attempted_at: datetime
    delivery_mode: str
    outcome: str
    error_message: str | None = None


class LeadListResponse(BaseModel):
    """Paginated API response schema for listing stored leads."""

    items: list[LeadResponse]
    total: int
    limit: int
    offset: int
