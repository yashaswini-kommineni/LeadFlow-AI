"""Centralized enumerations and constants shared across LeadFlow AI."""

from enum import Enum


class ServiceCategory(str, Enum):
    """Supported business service categories for incoming leads."""

    WEB_DEVELOPMENT = "Web Development"
    MOBILE_APPLICATION_DEVELOPMENT = "Mobile Application Development"
    SOFTWARE_INTEGRATION = "Software Integration"
    DATA_AND_AI_SOLUTIONS = "Data and AI Solutions"
    IT_CONSULTING = "IT Consulting"
    OTHER = "Other"


class ProcessingStatus(str, Enum):
    """Lifecycle states of lead AI analysis and workflow processing."""

    PENDING = "PENDING"
    ANALYSED = "ANALYSED"
    COMPLETED = "COMPLETED"
    NEEDS_MANUAL_REVIEW = "NEEDS_MANUAL_REVIEW"
    FAILED = "FAILED"


class EmailStatus(str, Enum):
    """Delivery states of the automated follow-up email."""

    PENDING = "PENDING"
    DRAFT = "DRAFT"
    SENT = "SENT"
    FAILED = "FAILED"
