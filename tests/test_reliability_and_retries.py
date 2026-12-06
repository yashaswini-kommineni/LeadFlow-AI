"""Phase 5 automated tests for bounded retries, safe SMTP retries, logging, and recovery."""

from collections.abc import Generator
from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
import smtplib
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.api.leads import get_sleep_fn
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
    get_email_sender,
    send_email_via_smtp,
)
from scripts.check_secrets import scan_files


@pytest.fixture()
def test_session_factory(tmp_path):
    """Create an isolated temporary SQLite database for each test."""
    db_path = tmp_path / "test_phase5.db"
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
    sleep_fn=None,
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
    app.dependency_overrides[get_sleep_fn] = lambda: (sleep_fn or (lambda _s: None))
    return TestClient(app)


ADMIN_HEADERS = {"X-Admin-Token": "test-admin-token"}


def _sample_payload(**overrides) -> dict:
    data = {
        "customer_name": "Devika Menon",
        "email": "devika.menon@example.com",
        "company_name": "PulseGrid Systems",
        "service_required": ServiceCategory.DATA_AND_AI_SOLUTIONS.value,
        "enquiry_description": "We need an automated invoice extraction pipeline.",
    }
    data.update(overrides)
    return data


def _sample_analysis() -> AIAnalysis:
    return AIAnalysis(
        requested_service=ServiceCategory.DATA_AND_AI_SOLUTIONS,
        lead_category=LeadCategory.NEW_PROJECT,
        priority=LeadPriority.MEDIUM,
        priority_reason="Genuine invoice extraction project without stated budget.",
        primary_requirements=["Automated invoice extraction pipeline"],
        summary="PulseGrid Systems is requesting an automated invoice extraction pipeline.",
    )


# 1, 4, 5, 6, 7: Transient AI failure followed by success + exponential backoff + no duplicate lead/email
def test_transient_ai_failure_retries_with_backoff_and_succeeds(test_session_factory) -> None:
    attempts = {"count": 0}
    delays: list[float] = []

    def flaky_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise AIAnalysisError("AI analysis failed: provider rate limit exceeded.", retryable=True)
        return _sample_analysis()

    cfg = Settings(
        email_mode="draft",
        ai_max_attempts=3,
        ai_retry_base_delay_seconds=1.0,
        ai_retry_max_delay_seconds=4.0,
    )
    with _make_client(test_session_factory, flaky_analyzer, lambda *_: None, cfg, delays.append) as client:
        resp = client.post("/api/leads", json=_sample_payload())
        assert resp.status_code == 201
        body = client.get(f"/api/admin/leads/{resp.json()['id']}", headers=ADMIN_HEADERS).json()
        assert body["processing_status"] == ProcessingStatus.ANALYZED.value
        assert body["email_status"] == EmailStatus.DRAFT.value
        assert body["retry_count"] == 2
        assert attempts["count"] == 3
        assert delays == [1.0, 2.0]

    with test_session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Lead)) == 1
        assert db.scalar(select(func.count()).select_from(EmailAttempt)) == 1
    app.dependency_overrides.clear()


# 2, 4: Backoff delay capped by AI_RETRY_MAX_DELAY_SECONDS and retry exhaustion falls back to MANUAL_REVIEW
def test_ai_retry_exhaustion_caps_delay_and_falls_back_to_manual_review(test_session_factory) -> None:
    delays: list[float] = []

    def always_transient(_c: str, _s: str, _e: str) -> AIAnalysis:
        raise AIAnalysisError("AI analysis failed: provider service unavailable.", retryable=True)

    cfg = Settings(
        email_mode="draft",
        ai_max_attempts=3,
        ai_retry_base_delay_seconds=2.0,
        ai_retry_max_delay_seconds=3.0,
    )
    with _make_client(test_session_factory, always_transient, lambda *_: None, cfg, delays.append) as client:
        resp = client.post("/api/leads", json=_sample_payload())
        assert resp.status_code == 201
        body = client.get(f"/api/admin/leads/{resp.json()['id']}", headers=ADMIN_HEADERS).json()
        assert body["processing_status"] == ProcessingStatus.MANUAL_REVIEW.value
        assert body["retry_count"] == 2
        assert body["email_status"] == EmailStatus.DRAFT.value
        assert body["summary"] is None
        assert delays == [2.0, 3.0]
    app.dependency_overrides.clear()


# 3: Permanent AI failure does NOT retry
def test_permanent_ai_failure_does_not_retry(test_session_factory) -> None:
    attempts = {"count": 0}
    delays: list[float] = []

    def permanent_fail(_c: str, _s: str, _e: str) -> AIAnalysis:
        attempts["count"] += 1
        raise AIAnalysisError("AI analysis failed: provider authentication error.", retryable=False)

    cfg = Settings(email_mode="draft", ai_max_attempts=3)
    with _make_client(test_session_factory, permanent_fail, lambda *_: None, cfg, delays.append) as client:
        resp = client.post("/api/leads", json=_sample_payload())
        assert resp.status_code == 201
        body = client.get(f"/api/admin/leads/{resp.json()['id']}", headers=ADMIN_HEADERS).json()
        assert body["processing_status"] == ProcessingStatus.MANUAL_REVIEW.value
        assert body["retry_count"] == 0
        assert attempts["count"] == 1
        assert delays == []
    app.dependency_overrides.clear()


# 9: Safe SMTP pre-submit retry succeeds on second attempt and records both attempts
def test_safe_smtp_pre_submit_retry_succeeds_and_records_attempts(test_session_factory) -> None:
    smtp_calls = {"count": 0}

    def flaky_pre_submit_sender(_to: str, _sub: str, _body: str) -> None:
        smtp_calls["count"] += 1
        if smtp_calls["count"] == 1:
            raise EmailDeliveryError("SMTP delivery failed: unable to connect to SMTP server.", retryable=True)

    cfg = Settings(email_mode="smtp")
    with _make_client(test_session_factory, lambda *_: _sample_analysis(), flaky_pre_submit_sender, cfg) as client:
        resp = client.post("/api/leads", json=_sample_payload())
        assert resp.status_code == 201
        body = client.get(f"/api/admin/leads/{resp.json()['id']}", headers=ADMIN_HEADERS).json()
        assert body["email_status"] == EmailStatus.SENT.value
        assert smtp_calls["count"] == 2

        attempts = client.get(f"/api/admin/leads/{body['id']}/email-attempts", headers=ADMIN_HEADERS).json()
        assert [a["outcome"] for a in attempts] == ["FAILED", "SENT"]
    app.dependency_overrides.clear()


# 10: No retry for uncertain post-submit SMTP timeout
def test_uncertain_post_submit_smtp_timeout_is_not_retried(test_session_factory) -> None:
    cfg = Settings(
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_username="sender@example.com",
        smtp_password="secret-password",
        smtp_use_tls=True,
        smtp_use_ssl=False,
    )
    mock_smtp = MagicMock()
    mock_smtp.__enter__.return_value = mock_smtp
    mock_smtp.send_message.side_effect = TimeoutError("socket timed out after DATA")

    with patch("backend.app.services.email_service.smtplib.SMTP", return_value=mock_smtp):
        with pytest.raises(EmailDeliveryError) as exc_info:
            send_email_via_smtp("devika.menon@example.com", "Subject", "Body", app_settings=cfg)
        assert exc_info.value.retryable is False
        assert "uncertain" in exc_info.value.user_message.lower()


# 11: Sanitized logging verification (events logged, sensitive data excluded)
def test_logging_records_events_without_sensitive_data(test_session_factory, caplog) -> None:
    caplog.set_level(logging.INFO, logger="leadflow")
    secret_enquiry = "SECRET_ENQUIRY_TEXT_SHOULD_NOT_BE_LOGGED"
    secret_email = "private.customer@example.com"

    fake_api_key = "AIza" + "FakeKeyShouldNeverAppearInLogs12345"
    cfg = Settings(
        email_mode="draft",
        gemini_api_key=fake_api_key,
        smtp_password="SuperSecretSmtpPassword",
    )
    with _make_client(test_session_factory, lambda *_: _sample_analysis(), lambda *_: None, cfg) as client:
        resp = client.post(
            "/api/leads",
            json=_sample_payload(email=secret_email, enquiry_description=secret_enquiry),
        )
        assert resp.status_code == 201

    combined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "event=lead_created" in combined_logs
    assert "stage=ai_analysis event=started" in combined_logs
    assert "event=completed" in combined_logs
    assert "event=draft_saved" in combined_logs
    assert secret_enquiry not in combined_logs
    assert secret_email not in combined_logs
    assert fake_api_key not in combined_logs
    assert "SuperSecretSmtpPassword" not in combined_logs
    app.dependency_overrides.clear()


# 13: Interrupted workflow identification endpoint
def test_interrupted_leads_endpoint_identifies_stale_records_only(test_session_factory) -> None:
    stale_time = datetime.now(timezone.utc) - timedelta(minutes=30)
    fresh_time = datetime.now(timezone.utc) - timedelta(minutes=1)

    with test_session_factory() as db:
        db.add_all(
            [
                Lead(
                    customer_name="Stale Analyzing",
                    email="s1@example.com",
                    company_name="Co1",
                    service_required=ServiceCategory.WEB_DEVELOPMENT.value,
                    enquiry_description="Stale analyzing",
                    processing_status=ProcessingStatus.ANALYZING.value,
                    email_status=EmailStatus.PENDING.value,
                    duplicate_fingerprint="fp-stale-1",
                    updated_at=stale_time,
                ),
                Lead(
                    customer_name="Stale Sending",
                    email="s2@example.com",
                    company_name="Co2",
                    service_required=ServiceCategory.WEB_DEVELOPMENT.value,
                    enquiry_description="Stale sending",
                    processing_status=ProcessingStatus.ANALYZED.value,
                    email_status=EmailStatus.SENDING.value,
                    duplicate_fingerprint="fp-stale-2",
                    updated_at=stale_time,
                ),
                Lead(
                    customer_name="Fresh Pending",
                    email="f1@example.com",
                    company_name="Co3",
                    service_required=ServiceCategory.WEB_DEVELOPMENT.value,
                    enquiry_description="Fresh pending",
                    processing_status=ProcessingStatus.PENDING.value,
                    email_status=EmailStatus.PENDING.value,
                    duplicate_fingerprint="fp-fresh-1",
                    updated_at=fresh_time,
                ),
                Lead(
                    customer_name="Completed Old",
                    email="c1@example.com",
                    company_name="Co4",
                    service_required=ServiceCategory.WEB_DEVELOPMENT.value,
                    enquiry_description="Completed",
                    processing_status=ProcessingStatus.ANALYZED.value,
                    email_status=EmailStatus.DRAFT.value,
                    duplicate_fingerprint="fp-done-1",
                    updated_at=stale_time,
                ),
            ]
        )
        db.commit()

    with _make_client(test_session_factory, lambda *_: _sample_analysis(), lambda *_: None, Settings()) as client:
        resp = client.get("/api/admin/interrupted?stale_after_minutes=10", headers=ADMIN_HEADERS)
        assert resp.status_code == 200
        names = {item["customer_name"] for item in resp.json()}
        assert names == {"Stale Analyzing", "Stale Sending"}
    app.dependency_overrides.clear()


# Secret scanner unit test
def test_secret_scanner_detects_patterns_without_printing(tmp_path: Path) -> None:
    clean_file = tmp_path / "clean.txt"
    clean_file.write_text("GEMINI_API_KEY=your_gemini_api_key_here\n", encoding="utf-8")
    dirty_file = tmp_path / "dirty.txt"
    dirty_file.write_text("GEMINI_API_KEY=" + "AIza" + "SyDummySecretValueForUnitTest12345\n", encoding="utf-8")

    assert scan_files([clean_file]) == []
    findings = scan_files([dirty_file])
    assert len(findings) == 1
    assert findings[0][1] == "Google/Gemini API Key"
