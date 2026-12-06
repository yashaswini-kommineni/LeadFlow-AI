"""Pydantic schema for validating structured AI lead analysis responses."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.core.constants import LeadCategory, LeadPriority, ServiceCategory


class AIAnalysis(BaseModel):
    """Validated structured output returned by the LLM lead analysis step."""

    model_config = ConfigDict(extra="forbid")

    requested_service: ServiceCategory = Field(
        ...,
        description="Best matching service category based on the actual enquiry.",
    )
    lead_category: LeadCategory = Field(
        ...,
        description="Business classification category for the enquiry.",
    )
    priority: LeadPriority = Field(
        ...,
        description="Commercial priority level: High, Medium, or Low.",
    )
    priority_reason: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Concise factual justification for the assigned priority.",
    )
    primary_requirements: list[str] = Field(
        ...,
        max_length=20,
        description="List of concrete customer requirements; empty list if none.",
    )
    summary: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Brief factual summary of the enquiry.",
    )

    @field_validator("priority_reason", "summary", mode="before")
    @classmethod
    def require_non_empty_string(cls, value: object, info) -> str:
        """Reject non-string, empty, or whitespace-only required text fields."""
        if not isinstance(value, str):
            raise ValueError(f"{info.field_name} must be a valid string.")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError(f"{info.field_name} cannot be empty or whitespace-only.")
        return cleaned

    @field_validator("primary_requirements", mode="before")
    @classmethod
    def validate_requirements_list(cls, value: object) -> list[str]:
        """Ensure primary_requirements is a list of non-empty strings (may be empty)."""
        if not isinstance(value, list):
            raise ValueError("primary_requirements must be a list of strings.")
        cleaned_items: list[str] = []
        for idx, item in enumerate(value):
            if not isinstance(item, str):
                raise ValueError(
                    f"primary_requirements[{idx}] must be a string."
                )
            stripped = item.strip()
            if not stripped:
                raise ValueError(
                    f"primary_requirements[{idx}] cannot be empty or whitespace-only."
                )
            if len(stripped) > 300:
                raise ValueError(
                    f"primary_requirements[{idx}] exceeds maximum length of 300 characters."
                )
            cleaned_items.append(stripped)
        return cleaned_items
