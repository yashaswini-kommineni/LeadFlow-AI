"""Phase 4 automated tests for email generation, SMTP delivery, attempt history, and full workflow.

Note: These tests use mocked/stubbed AI and SMTP functions against isolated temporary
SQLite databases. They do not send real emails or make real Gemini API calls.
"""

from collections.abc import Generator
import smtplib
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.auth import get_app_settings
from backend.app.core.config import Settings
from backend.app.core.constants import (
    EmailStatus,
    LeadCategory,
    LeadPriority,
    ProcessingStatus,
    ServiceCategory,
)
from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.models.email_attempt import EmailAttempt
from backend.app.models.lead import Lead
from backend.app.schemas.ai import AIAnalysis
from backend.app.services.ai_service import AIAnalysisError, get_lead_analyzer
from backend.app.services.email_service import (
    EmailDeliveryError,
    generate_acknowledgement_email,
    get_email_sender,
    sanitize_header_value,
    send_email_via_smtp,
)
from backend.app.services.lead_service import DatabaseOperationError


@pytest.fixture()
def test_session_factory(tmp_path):
    """Create an isolated temporary SQLite database for each test."""
    db_path = tmp_path / "test_phase4.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    try:
        yield TestingSessionLocal
    finally:
        engine.dispose()


def _make_client(
    test_session_factory,
    analyzer_fn,
    email_sender_fn,
    app_settings: Settings,
) -> TestClient:
    def override_get_db() -> Generator[Session, None, None]:
        db = test_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_lead_analyzer] = lambda: analyzer_fn
    app.dependency_overrides[get_email_sender] = lambda: email_sender_fn
    app.dependency_overrides[get_app_settings] = lambda: Settings(
        **{**app_settings.__dict__, "admin_token": "test-admin-token"}
    )
    return TestClient(app)


ADMIN_HEADERS = {"X-Admin-Token": "test-admin-token"}


def _sample_payload(**overrides) -> dict:
    data = {
        "customer_name": "Neha Kapoor",
        "email": "neha.kapoor@example.com",
        "company_name": "Veritas Cloud Pvt Ltd",
        "service_required": ServiceCategory.WEB_DEVELOPMENT.value,
        "enquiry_description": "We need a B2B customer portal with SSO login.",
    }
    data.update(overrides)
    return data


def _sample_ai_analysis(**overrides) -> AIAnalysis:
    data = {
        "requested_service": ServiceCategory.WEB_DEVELOPMENT,
        "lead_category": LeadCategory.NEW_PROJECT,
        "priority": LeadPriority.HIGH,
        "priority_reason": "Defined B2B portal scope and readiness to discuss.",
        "primary_requirements": ["B2B customer portal", "SSO login"],
        "summary": "Veritas Cloud needs a B2B customer portal with SSO login.",
    }
    data.update(overrides)
    return AIAnalysis(**data)


# 1, 2, 3, 5, 6, 16, 24: Draft mode end-to-end workflow + personalised email + no SMTP call + attempt history
def test_end_to_end_draft_mode_generates_personalised_email_without_smtp(test_session_factory) -> None:
    smtp_calls = []

    def stub_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        return _sample_ai_analysis()

    def spy_sender(to_email: str, subject: str, body: str) -> None:
        smtp_calls.append((to_email, subject, body))

    cfg = Settings(email_mode="draft", company_name="NovaTech Services", company_email="sales@novatech.example.com")
    with _make_client(test_session_factory, stub_analyzer, spy_sender, cfg) as client:
        resp = client.post("/api/leads", json=_sample_payload())
        assert resp.status_code == 201
        lead_id = resp.json()["id"]
        body = client.get(f"/api/admin/leads/{lead_id}", headers=ADMIN_HEADERS).json()
        assert body["processing_status"] == ProcessingStatus.ANALYZED.value
        assert body["email_status"] == EmailStatus.DRAFT.value
        assert body["email_error"] is None
        assert "Web Development" in body["email_subject"]
        assert "Neha Kapoor" in body["email_body"]
        assert "B2B customer portal" in body["email_body"]
        assert "SSO login" in body["email_body"]
        assert "NovaTech Services" in body["email_body"]
        # Ensure internal priority labels or guaranteed prices are not exposed
        assert "High" not in body["email_body"]
        assert len(smtp_calls) == 0

        attempts_resp = client.get(f"/api/admin/leads/{body['id']}/email-attempts", headers=ADMIN_HEADERS)
        assert attempts_resp.status_code == 200
        attempts = attempts_resp.json()
        assert len(attempts) == 1
        assert attempts[0]["delivery_mode"] == "draft"
        assert attempts[0]["outcome"] == "DRAFT"
    app.dependency_overrides.clear()


# 4: Relevant content across all 6 lead categories
@pytest.mark.parametrize(
    "category,expected_phrase",
    [
        (LeadCategory.NEW_PROJECT, "project requirements"),
        (LeadCategory.EXISTING_PROJECT_ENHANCEMENT, "existing system"),
        (LeadCategory.SUPPORT_AND_MAINTENANCE, "support"),
        (LeadCategory.CONSULTATION, "consultants"),
        (LeadCategory.GENERAL_ENQUIRY, "reviewing your enquiry"),
        (LeadCategory.SPAM_OR_IRRELEVANT, "manual review"),
    ],
)
def test_email_templates_vary_appropriately_across_categories(
    category: LeadCategory, expected_phrase: str
) -> None:
    lead = Lead(
        customer_name="Karan Mehta",
        email="karan@example.com",
        company_name="Orbit Co",
        service_required=ServiceCategory.WEB_DEVELOPMENT.value,
        enquiry_description="Sample enquiry text.",
        requested_service=ServiceCategory.WEB_DEVELOPMENT.value,
        lead_category=category.value,
        priority=LeadPriority.MEDIUM.value,
        primary_requirements=["Sample requirement"],
        summary="Orbit Co submitted an enquiry.",
        processing_status=ProcessingStatus.ANALYZED.value,
        duplicate_fingerprint="fp-cat",
    )
    generated = generate_acknowledgement_email(lead, Settings())
    assert "Karan Mehta" in generated.body
    assert expected_phrase.lower() in generated.body.lower()


# 7, 8, 16: Successful mocked SMTP delivery -> SENT status + attempt recorded
def test_smtp_mode_success_sets_sent_and_records_attempt(test_session_factory) -> None:
    sent_messages = []

    def stub_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        return _sample_ai_analysis()

    def mock_sender(to_email: str, subject: str, body: str) -> None:
        sent_messages.append((to_email, subject, body))

    cfg = Settings(email_mode="smtp")
    with _make_client(test_session_factory, stub_analyzer, mock_sender, cfg) as client:
        resp = client.post("/api/leads", json=_sample_payload())
        assert resp.status_code == 201
        lead_id = resp.json()["id"]
        body = client.get(f"/api/admin/leads/{lead_id}", headers=ADMIN_HEADERS).json()
        assert body["email_status"] == EmailStatus.SENT.value
        assert body["email_error"] is None
        assert len(sent_messages) == 1
        assert sent_messages[0][0] == "neha.kapoor@example.com"

        attempts = client.get(f"/api/admin/leads/{body['id']}/email-attempts", headers=ADMIN_HEADERS).json()
        assert len(attempts) == 1
        assert attempts[0]["delivery_mode"] == "smtp"
        assert attempts[0]["outcome"] == "SENT"
    app.dependency_overrides.clear()


# 9, 10, 11, 12, 13: Real send_email_via_smtp failure mapping
def test_missing_smtp_config_raises_sanitized_error() -> None:
    cfg = Settings(smtp_host="", smtp_username="", smtp_password="")
    with pytest.raises(EmailDeliveryError, match="missing SMTP_HOST"):
        send_email_via_smtp("user@example.com", "Subject", "Body", app_settings=cfg)


@pytest.mark.parametrize(
    "smtp_exc,expected_text",
    [
        (smtplib.SMTPAuthenticationError(535, b"Auth failed"), "authentication error"),
        (smtplib.SMTPConnectError(421, b"Cannot connect"), "unable to connect"),
        (TimeoutError("timed out"), "timed out"),
        (smtplib.SMTPRecipientsRefused({"user@example.com": (550, b"No such user")}), "refused"),
    ],
)
def test_smtp_exceptions_mapped_to_sanitized_errors(smtp_exc: Exception, expected_text: str) -> None:
    cfg = Settings(
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_username="sender@example.com",
        smtp_password="super-secret-password",
        smtp_use_tls=True,
        smtp_use_ssl=False,
    )
    mock_smtp = MagicMock()
    mock_smtp.__enter__.return_value = mock_smtp
    mock_smtp.login.side_effect = smtp_exc

    with patch("backend.app.services.email_service.smtplib.SMTP", return_value=mock_smtp):
        with pytest.raises(EmailDeliveryError) as exc_info:
            send_email_via_smtp("user@example.com", "Hello", "Body", app_settings=cfg)
        assert expected_text in exc_info.value.user_message
        assert "super-secret-password" not in exc_info.value.user_message


# 14, 15, 16: Email failure preserves original lead, AI analysis, and records FAILED attempt
def test_email_failure_preserves_lead_and_ai_analysis(test_session_factory) -> None:
    def stub_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        return _sample_ai_analysis()

    def failing_sender(_to: str, _sub: str, _body: str) -> None:
        raise EmailDeliveryError("SMTP delivery failed: authentication error.")

    cfg = Settings(email_mode="smtp")
    with _make_client(test_session_factory, stub_analyzer, failing_sender, cfg) as client:
        resp = client.post("/api/leads", json=_sample_payload())
        assert resp.status_code == 201
        lead_id = resp.json()["id"]
        body = client.get(f"/api/admin/leads/{lead_id}", headers=ADMIN_HEADERS).json()
        assert body["processing_status"] == ProcessingStatus.ANALYZED.value
        assert body["priority"] == "High"
        assert body["summary"] == "Veritas Cloud needs a B2B customer portal with SSO login."
        assert body["email_status"] == EmailStatus.FAILED.value
        assert body["email_error"] == "SMTP delivery failed: authentication error."
        assert body["email_subject"] is not None
        assert body["email_body"] is not None

        attempts = client.get(f"/api/admin/leads/{body['id']}/email-attempts", headers=ADMIN_HEADERS).json()
        assert len(attempts) == 1
        assert attempts[0]["outcome"] == "FAILED"
        assert attempts[0]["error_message"] == "SMTP delivery failed: authentication error."
    app.dependency_overrides.clear()


# 17 & 18: Invalid or duplicate submissions trigger neither AI nor email calls
def test_invalid_and_duplicate_submissions_skip_ai_and_email(test_session_factory) -> None:
    counts = {"ai": 0, "email": 0}

    def counting_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        counts["ai"] += 1
        return _sample_ai_analysis()

    def counting_sender(_to: str, _sub: str, _body: str) -> None:
        counts["email"] += 1

    cfg = Settings(email_mode="smtp")
    with _make_client(test_session_factory, counting_analyzer, counting_sender, cfg) as client:
        assert client.post("/api/leads", json=_sample_payload(email="bad")).status_code == 422
        assert counts == {"ai": 0, "email": 0}

        assert client.post("/api/leads", json=_sample_payload()).status_code == 201
        assert counts == {"ai": 1, "email": 1}

        assert client.post("/api/leads", json=_sample_payload()).status_code == 409
        assert counts == {"ai": 1, "email": 1}
    app.dependency_overrides.clear()


# 19: Manual-review fallback produces safe acknowledgement without inventing AI analysis
def test_manual_review_fallback_produces_safe_acknowledgement(test_session_factory) -> None:
    def failing_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        raise AIAnalysisError("AI analysis failed: request timed out.")

    def spy_sender(_to: str, _sub: str, _body: str) -> None:
        pass

    cfg = Settings(email_mode="draft")
    with _make_client(test_session_factory, failing_analyzer, spy_sender, cfg) as client:
        resp = client.post("/api/leads", json=_sample_payload())
        assert resp.status_code == 201
        lead_id = resp.json()["id"]
        body = client.get(f"/api/admin/leads/{lead_id}", headers=ADMIN_HEADERS).json()
        assert body["processing_status"] == ProcessingStatus.MANUAL_REVIEW.value
        assert body["email_status"] == EmailStatus.DRAFT.value
        assert "Neha Kapoor" in body["email_body"]
        assert "Web Development" in body["email_body"]
        assert "reviewing" in body["email_body"].lower()
    app.dependency_overrides.clear()


# 20: Spam enquiry never triggers automatic SMTP delivery even in smtp mode
def test_spam_enquiry_never_triggers_smtp_even_in_smtp_mode(test_session_factory) -> None:
    smtp_calls = []

    def spam_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        return _sample_ai_analysis(
            requested_service=ServiceCategory.OTHER,
            lead_category=LeadCategory.SPAM_OR_IRRELEVANT,
            priority=LeadPriority.LOW,
            primary_requirements=[],
            summary="Unsolicited promotional spam.",
        )

    def spy_sender(to_email: str, subject: str, body: str) -> None:
        smtp_calls.append((to_email, subject, body))

    cfg = Settings(email_mode="smtp")
    with _make_client(test_session_factory, spam_analyzer, spy_sender, cfg) as client:
        resp = client.post(
            "/api/leads",
            json=_sample_payload(enquiry_description="Buy 10000 SEO backlinks today!"),
        )
        assert resp.status_code == 201
        body = client.get(f"/api/admin/leads/{resp.json()['id']}", headers=ADMIN_HEADERS).json()
        assert body["email_status"] == EmailStatus.DRAFT.value
        assert len(smtp_calls) == 0
    app.dependency_overrides.clear()


# 21: Email header injection rejected
def test_email_header_injection_rejected() -> None:
    with pytest.raises(EmailDeliveryError, match="unsafe control characters"):
        sanitize_header_value("Victim\r\nBcc: attacker@example.com", "customer_name")

    cfg = Settings(
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_username="sender@example.com",
        smtp_password="secret",
    )
    with pytest.raises(EmailDeliveryError, match="unsafe control characters"):
        send_email_via_smtp("user@example.com\nBcc:evil@example.com", "Hi", "Body", app_settings=cfg)


# 22: DB failure before sending prevents SMTP call
def test_db_failure_before_sending_prevents_smtp_call(test_session_factory) -> None:
    smtp_calls = []

    def stub_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        return _sample_ai_analysis()

    def spy_sender(to_email: str, subject: str, body: str) -> None:
        smtp_calls.append((to_email, subject, body))

    cfg = Settings(email_mode="smtp")
    with _make_client(test_session_factory, stub_analyzer, spy_sender, cfg) as client:
        with patch(
            "backend.app.services.workflow_service.mark_email_sending",
            side_effect=DatabaseOperationError("DB unavailable before SMTP."),
        ):
            resp = client.post("/api/leads", json=_sample_payload())
            assert resp.status_code == 503
            assert len(smtp_calls) == 0
    app.dependency_overrides.clear()


# 23: DB failure after SMTP acceptance reports uncertain delivery without false SENT claim
def test_db_failure_after_smtp_acceptance_reports_uncertain_outcome(test_session_factory) -> None:
    def stub_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        return _sample_ai_analysis()

    def ok_sender(_to: str, _sub: str, _body: str) -> None:
        pass

    cfg = Settings(email_mode="smtp")
    with _make_client(test_session_factory, stub_analyzer, ok_sender, cfg) as client:
        with patch(
            "backend.app.services.workflow_service.mark_email_sent",
            side_effect=DatabaseOperationError(
                "Lead 1 was saved and SMTP accepted the email, but recording the final SENT status failed. "
                "Delivery outcome is uncertain; please reconcile manually before retrying."
            ),
        ):
            resp = client.post("/api/leads", json=_sample_payload())
            assert resp.status_code == 503
            assert "uncertain" in resp.json()["detail"].lower()

    # Lead remains persisted in SENDING state for manual reconciliation
    with test_session_factory() as db:
        lead = db.scalar(select(Lead))
        assert lead is not None
        assert lead.email_status == EmailStatus.SENDING.value
    app.dependency_overrides.clear()


# 25: Existing lead records remain intact alongside new EmailAttempt records
def test_existing_lead_records_remain_intact(test_session_factory) -> None:
    with test_session_factory() as db:
        legacy = Lead(
            customer_name="Legacy User",
            email="legacy@example.com",
            company_name="Legacy Co",
            service_required=ServiceCategory.IT_CONSULTING.value,
            enquiry_description="Legacy Phase 2 record.",
            processing_status=ProcessingStatus.PENDING.value,
            email_status=EmailStatus.PENDING.value,
            duplicate_fingerprint="legacy-fp-phase4",
        )
        db.add(legacy)
        db.commit()
        legacy_id = legacy.id

    def stub_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        return _sample_ai_analysis()

    cfg = Settings(email_mode="draft")
    with _make_client(test_session_factory, stub_analyzer, lambda *_: None, cfg) as client:
        assert client.post("/api/leads", json=_sample_payload()).status_code == 201
        legacy_resp = client.get(f"/api/admin/leads/{legacy_id}", headers=ADMIN_HEADERS)
        assert legacy_resp.status_code == 200
        assert legacy_resp.json()["processing_status"] == "PENDING"
        assert legacy_resp.json()["email_status"] == "PENDING"
        assert client.get(f"/api/admin/leads/{legacy_id}/email-attempts", headers=ADMIN_HEADERS).json() == []
    app.dependency_overrides.clear()
