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


class LeadPriority(str, Enum):
    """AI-assigned priority levels for incoming business leads."""

    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class LeadCategory(str, Enum):
    """AI-assigned business classification categories for incoming leads."""

    NEW_PROJECT = "New Project"
    EXISTING_PROJECT_ENHANCEMENT = "Existing Project Enhancement"
    SUPPORT_AND_MAINTENANCE = "Support and Maintenance"
    CONSULTATION = "Consultation"
    GENERAL_ENQUIRY = "General Enquiry"
    SPAM_OR_IRRELEVANT = "Spam or Irrelevant"


class ProcessingStatus(str, Enum):
    """Lifecycle states of lead AI analysis and workflow processing."""

    PENDING = "PENDING"
    ANALYZING = "ANALYZING"
    ANALYZED = "ANALYZED"
    MANUAL_REVIEW = "MANUAL_REVIEW"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class EmailStatus(str, Enum):
    """Delivery states of the automated follow-up email."""

    PENDING = "PENDING"
    DRAFT = "DRAFT"
    SENDING = "SENDING"
    SENT = "SENT"
    FAILED = "FAILED"
