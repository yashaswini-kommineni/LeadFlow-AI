"""Personalised plain-text email generation and Python SMTP delivery service."""

from collections.abc import Callable
from dataclasses import dataclass
from email.message import EmailMessage
import smtplib
import ssl

from backend.app.core.config import Settings, settings as default_settings
from backend.app.core.constants import LeadCategory, LeadPriority, ProcessingStatus
from backend.app.core.logging_config import get_logger
from backend.app.models.lead import Lead

logger = get_logger("email_service")

EmailSenderFn = Callable[[str, str, str], None]

_PLACEHOLDER_VALUES = {
    "",
    "your_smtp_email_here",
    "your_smtp_app_password_here",
}


class EmailDeliveryError(Exception):
    """Sanitized exception raised when email validation or SMTP delivery fails."""

    def __init__(
        self,
        user_message: str,
        retryable: bool = False,
        uncertain: bool = False,
    ) -> None:
        super().__init__(user_message)
        self.user_message = user_message
        self.retryable = retryable
        self.uncertain = uncertain


@dataclass(frozen=True)
class GeneratedEmail:
    """Plain-text email subject and body produced by deterministic templates."""

    subject: str
    body: str


def sanitize_header_value(value: str, field_name: str) -> str:
    """Reject CR, LF, and NUL characters to prevent email header injection."""
    if not isinstance(value, str) or not value.strip():
        raise EmailDeliveryError(f"Email failed: invalid or empty {field_name}.", retryable=False)
    if any(ch in value for ch in ("\r", "\n", "\x00")):
        raise EmailDeliveryError(
            f"Email failed: unsafe control characters detected in {field_name}.",
            retryable=False,
        )
    return " ".join(value.strip().split())


def _safe_inline_text(value: str, max_len: int = 160) -> str:
    """Collapse newlines/spaces in untrusted text so it is safe for single-line references."""
    collapsed = " ".join(value.replace("\x00", "").split())
    if len(collapsed) <= max_len:
        return collapsed
    return collapsed[: max_len - 3].rstrip() + "..."


def _category_next_steps(lead: Lead) -> str:
    """Return category-appropriate next steps without making unguaranteed commitments."""
    category = lead.lead_category
    if category == LeadCategory.NEW_PROJECT.value:
        steps = (
            "Our solutions team is reviewing your project requirements to prepare "
            "an initial technical perspective and suggested next steps."
        )
    elif category == LeadCategory.EXISTING_PROJECT_ENHANCEMENT.value:
        steps = (
            "Our engineering team is reviewing your enhancement goals so we can "
            "discuss how best to build on your existing system."
        )
    elif category == LeadCategory.SUPPORT_AND_MAINTENANCE.value:
        steps = (
            "Our support specialists are reviewing the issue details you shared "
            "and will follow up regarding troubleshooting and support options."
        )
    elif category == LeadCategory.CONSULTATION.value:
        steps = (
            "One of our consultants is reviewing your advisory request and will "
            "follow up to coordinate an introductory discussion."
        )
    elif category == LeadCategory.SPAM_OR_IRRELEVANT.value:
        return (
            "Internal Note (Draft Only): This enquiry was flagged for manual review "
            "before any external reply is sent."
        )
    else:
        steps = (
            "A member of our team is reviewing your enquiry and will follow up "
            "with relevant information."
        )

    if lead.priority == LeadPriority.HIGH.value:
        steps += (
            " If helpful, we would be glad to arrange a discovery consultation "
            "once our team completes this initial review."
        )
    return steps


def generate_acknowledgement_email(
    lead: Lead,
    app_settings: Settings = default_settings,
) -> GeneratedEmail:
    """Generate a personalised plain-text acknowledgement email without inventing commitments."""
    customer_name = sanitize_header_value(lead.customer_name, "customer_name")
    company_name = _safe_inline_text(app_settings.company_name, max_len=100)
    service_label = _safe_inline_text(
        lead.requested_service or lead.service_required,
        max_len=100,
    )

    if lead.lead_category == LeadCategory.SPAM_OR_IRRELEVANT.value:
        subject = sanitize_header_value(
            f"[Draft - Manual Review] Enquiry from {customer_name}",
            "subject",
        )
        body = (
            f"Hello {customer_name},\n\n"
            f"Thank you for reaching out to {company_name}. "
            "Your message has been received and logged for review by our team.\n\n"
            f"{_category_next_steps(lead)}\n\n"
            f"Best regards,\n{company_name}\n{app_settings.company_email}"
        )
        return GeneratedEmail(subject=subject, body=body)

    subject = sanitize_header_value(
        f"Thank you for your {service_label} enquiry - {company_name}",
        "subject",
    )

    if lead.processing_status == ProcessingStatus.MANUAL_REVIEW.value or not lead.summary:
        enquiry_excerpt = _safe_inline_text(lead.enquiry_description, max_len=200)
        body = (
            f"Dear {customer_name},\n\n"
            f"Thank you for contacting {company_name} on behalf of {lead.company_name} "
            f"regarding {service_label}.\n\n"
            f"We have received your enquiry (\"{enquiry_excerpt}\") and our team is "
            "currently reviewing the details you shared.\n\n"
            "A team member will follow up with you shortly to discuss your needs "
            "and potential next steps.\n\n"
            f"Best regards,\n{company_name}\n{app_settings.company_email}"
        )
        return GeneratedEmail(subject=subject, body=body)

    summary_ref = _safe_inline_text(lead.summary, max_len=300)
    requirements = lead.primary_requirements or []
    req_block = ""
    if requirements:
        bullet_lines = "\n".join(
            f"- {_safe_inline_text(req, max_len=180)}" for req in requirements[:6]
        )
        req_block = f"\nKey points we noted from your enquiry:\n{bullet_lines}\n"

    next_steps = _category_next_steps(lead)
    body = (
        f"Dear {customer_name},\n\n"
        f"Thank you for contacting {company_name} regarding {service_label} "
        f"for {lead.company_name}.\n\n"
        f"We have reviewed your enquiry: {summary_ref}\n"
        f"{req_block}\n"
        f"{next_steps}\n\n"
        "Please note that any timelines, scope estimates, or pricing will be shared "
        "only after a formal discussion with our team.\n\n"
        f"Best regards,\n{company_name}\n{app_settings.company_email}"
    )
    return GeneratedEmail(subject=subject, body=body)


def _validate_smtp_settings(app_settings: Settings) -> None:
    """Ensure required SMTP settings are present before attempting network delivery."""
    if not app_settings.smtp_host.strip():
        raise EmailDeliveryError("SMTP delivery failed: missing SMTP_HOST configuration.", retryable=False)
    if app_settings.smtp_port <= 0 or app_settings.smtp_port > 65535:
        raise EmailDeliveryError("SMTP delivery failed: invalid SMTP_PORT configuration.", retryable=False)
    if app_settings.smtp_use_tls and app_settings.smtp_use_ssl:
        raise EmailDeliveryError(
            "SMTP delivery failed: SMTP_USE_TLS and SMTP_USE_SSL cannot both be enabled.",
            retryable=False,
        )
    username = app_settings.smtp_username.strip()
    password = app_settings.smtp_password.strip()
    if username in _PLACEHOLDER_VALUES or password in _PLACEHOLDER_VALUES:
        raise EmailDeliveryError(
            "SMTP delivery failed: missing or placeholder SMTP credentials.",
            retryable=False,
        )


def send_email_via_smtp(
    recipient_email: str,
    subject: str,
    body: str,
    app_settings: Settings = default_settings,
) -> None:
    """Send a plain-text email using Python smtplib and EmailMessage.

    Tracks whether message submission started so pre-submit transient failures can
    be distinguished from ambiguous post-submit interruptions.
    """
    _validate_smtp_settings(app_settings)

    clean_recipient = sanitize_header_value(recipient_email, "recipient_email")
    clean_subject = sanitize_header_value(subject, "subject")
    clean_sender = sanitize_header_value(app_settings.company_email, "company_email")
    clean_company = sanitize_header_value(app_settings.company_name, "company_name")

    msg = EmailMessage()
    msg["From"] = f"{clean_company} <{clean_sender}>"
    msg["To"] = clean_recipient
    msg["Subject"] = clean_subject
    msg.set_content(body)

    timeout = app_settings.smtp_timeout_seconds
    host = app_settings.smtp_host.strip()
    port = app_settings.smtp_port
    ssl_context = ssl.create_default_context()
    submitted = False

    try:
        if app_settings.smtp_use_ssl:
            with smtplib.SMTP_SSL(host, port, timeout=timeout, context=ssl_context) as server:
                server.login(app_settings.smtp_username.strip(), app_settings.smtp_password)
                submitted = True
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=timeout) as server:
                server.ehlo()
                if app_settings.smtp_use_tls:
                    server.starttls(context=ssl_context)
                    server.ehlo()
                server.login(app_settings.smtp_username.strip(), app_settings.smtp_password)
                submitted = True
                server.send_message(msg)
    except smtplib.SMTPAuthenticationError as exc:
        logger.warning("stage=smtp event=auth_failed")
        raise EmailDeliveryError("SMTP delivery failed: authentication error.", retryable=False) from exc
    except smtplib.SMTPRecipientsRefused as exc:
        logger.warning("stage=smtp event=recipient_refused")
        raise EmailDeliveryError("SMTP delivery failed: recipient address was refused.", retryable=False) from exc
    except smtplib.SMTPConnectError as exc:
        logger.warning("stage=smtp event=connect_failed_pre_submit")
        raise EmailDeliveryError("SMTP delivery failed: unable to connect to SMTP server.", retryable=True) from exc
    except smtplib.SMTPServerDisconnected as exc:
        if submitted:
            logger.error("stage=smtp event=server_disconnected_post_submit outcome=uncertain")
            raise EmailDeliveryError(
                "SMTP delivery failed: server disconnected after submission; delivery outcome is uncertain.",
                retryable=False,
                uncertain=True,
            ) from exc
        logger.warning("stage=smtp event=server_disconnected_pre_submit")
        raise EmailDeliveryError(
            "SMTP delivery failed: server disconnected before message submission.",
            retryable=True,
            uncertain=False,
        ) from exc
    except smtplib.SMTPException as exc:
        logger.warning("stage=smtp event=server_error type=%s submitted=%s", type(exc).__name__, submitted)
        raise EmailDeliveryError("SMTP delivery failed: server rejected the message.", retryable=False) from exc
    except TimeoutError as exc:
        if submitted:
            logger.error("stage=smtp event=timeout_post_submit outcome=uncertain")
            raise EmailDeliveryError(
                "SMTP delivery failed: connection timed out after submission; delivery outcome is uncertain.",
                retryable=False,
                uncertain=True,
            ) from exc
        logger.warning("stage=smtp event=timeout_pre_submit")
        raise EmailDeliveryError("SMTP delivery failed: connection timed out.", retryable=True) from exc
    except OSError as exc:
        if submitted:
            logger.error("stage=smtp event=network_error_post_submit outcome=uncertain")
            raise EmailDeliveryError(
                "SMTP delivery failed: network interrupted after submission; delivery outcome is uncertain.",
                retryable=False,
                uncertain=True,
            ) from exc
        logger.warning("stage=smtp event=network_error_pre_submit")
        raise EmailDeliveryError("SMTP delivery failed: network connection error.", retryable=True) from exc


def get_email_sender() -> EmailSenderFn:
    """FastAPI dependency returning the active SMTP sender callable."""
    return send_email_via_smtp
