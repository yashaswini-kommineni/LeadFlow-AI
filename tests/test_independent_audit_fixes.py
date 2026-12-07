"""Focused regression tests for the independent source-code audit corrections."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import smtplib
import ssl
import subprocess
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.orm import sessionmaker

from backend.app.api.leads import get_sleep_fn
from backend.app.core.auth import get_app_settings
from backend.app.core.config import Settings
from backend.app.core.constants import EmailStatus, LeadCategory, LeadPriority, ServiceCategory
from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.models.email_attempt import EmailAttempt
from backend.app.models.lead import Lead
from backend.app.schemas.ai import AIAnalysis
from backend.app.schemas.lead import LeadCreate
from backend.app.services.ai_service import get_lead_analyzer
from backend.app.services.email_service import (
    EmailDeliveryError,
    get_email_sender,
    send_email_via_smtp,
)
from backend.app.services.lead_service import (
    get_admin_stats,
    record_human_approval_draft,
)
from backend.app.services.workflow_service import process_lead_submission
from scripts import check_secrets

ADMIN_HEADERS = {"X-Admin-Token": "audit-admin-token"}


@pytest.fixture()
def audit_session_factory(tmp_path):
    db_file = tmp_path / "test_audit.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _rec) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    yield TestingSessionLocal
    engine.dispose()


def _sample_ai() -> AIAnalysis:
    return AIAnalysis(
        requested_service=ServiceCategory.DATA_AND_AI_SOLUTIONS,
        lead_category=LeadCategory.NEW_PROJECT,
        priority=LeadPriority.HIGH,
        priority_reason="Clear project scope and timeline.",
        primary_requirements=["Automation pipeline"],
        summary="Client requests AI automation pipeline.",
    )


def _sample_payload(**overrides) -> dict:
    data = {
        "customer_name": "Riya Patel",
        "email": "riya@auditco.example",
        "company_name": "AuditCo",
        "service_required": ServiceCategory.DATA_AND_AI_SOLUTIONS.value,
        "enquiry_description": "Need AI workflow automation within 4 weeks.",
    }
    data.update(overrides)
    return data


def _make_client(session_factory, email_sender_fn, cfg: Settings) -> TestClient:
    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_lead_analyzer] = lambda: (lambda _c, _s, _e: _sample_ai())
    app.dependency_overrides[get_email_sender] = lambda: email_sender_fn
    app.dependency_overrides[get_app_settings] = lambda: cfg
    app.dependency_overrides[get_sleep_fn] = lambda: (lambda _sec: None)
    return TestClient(app)


# 1. SMTP Uncertainty: distinguish pre-submit vs post-submit SMTPServerDisconnected
def test_smtp_server_disconnected_distinguishes_pre_vs_post_submit() -> None:
    cfg = Settings(
        email_mode="smtp",
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_username="bot@example.com",
        smtp_password="secret",
        smtp_use_tls=True,
        smtp_use_ssl=False,
    )

    # Pre-submit disconnect during login -> retryable=True, uncertain=False
    pre_server = MagicMock()
    pre_server.login.side_effect = smtplib.SMTPServerDisconnected("dropped before send")
    pre_ctx = MagicMock()
    pre_ctx.__enter__.return_value = pre_server
    with patch("backend.app.services.email_service.smtplib.SMTP", return_value=pre_ctx):
        with pytest.raises(EmailDeliveryError) as exc_info:
            send_email_via_smtp("user@example.com", "Hello", "Body", app_settings=cfg)
        assert exc_info.value.retryable is True
        assert exc_info.value.uncertain is False

    # Post-submit disconnect during send_message -> retryable=False, uncertain=True
    post_server = MagicMock()
    post_server.send_message.side_effect = smtplib.SMTPServerDisconnected("dropped after DATA")
    post_ctx = MagicMock()
    post_ctx.__enter__.return_value = post_server
    with patch("backend.app.services.email_service.smtplib.SMTP", return_value=post_ctx):
        with pytest.raises(EmailDeliveryError) as exc_info:
            send_email_via_smtp("user@example.com", "Hello", "Body", app_settings=cfg)
        assert exc_info.value.retryable is False
        assert exc_info.value.uncertain is True


# 1b. Post-submit uncertain outcome preserves SENDING, logs UNCERTAIN attempt, and blocks retry/approval
def test_uncertain_smtp_preserves_sending_and_blocks_retry_and_approval(audit_session_factory) -> None:
    attempts = 0

    def post_submit_timeout(_to: str, _sub: str, _body: str) -> None:
        nonlocal attempts
        attempts += 1
        raise EmailDeliveryError(
            "SMTP delivery failed: connection timed out after submission; delivery outcome is uncertain.",
            retryable=False,
            uncertain=True,
        )

    cfg = Settings(email_mode="smtp", admin_token="audit-admin-token")
    with _make_client(audit_session_factory, post_submit_timeout, cfg) as client:
        resp = client.post("/api/leads", json=_sample_payload())
        assert resp.status_code == 201
        lead_id = resp.json()["id"]
        assert attempts == 1

        lead_detail = client.get(f"/api/admin/leads/{lead_id}", headers=ADMIN_HEADERS).json()
        assert lead_detail["email_status"] == EmailStatus.SENDING.value
        assert "uncertain" in lead_detail["email_error"].lower()

        attempt_rows = client.get(
            f"/api/admin/leads/{lead_id}/email-attempts", headers=ADMIN_HEADERS
        ).json()
        assert any(a["outcome"] == "UNCERTAIN" for a in attempt_rows)

        retry_resp = client.post(f"/api/admin/leads/{lead_id}/retry", headers=ADMIN_HEADERS)
        assert retry_resp.status_code == 409

        approve_resp = client.post(
            f"/api/admin/leads/{lead_id}/approve-email",
            headers=ADMIN_HEADERS,
            json={"approve": True, "send_immediately": True},
        )
        assert approve_resp.status_code == 409
    app.dependency_overrides.clear()


# 2. SMTP Retry Concurrency: retry loop reacquires mark_email_sending on attempt 2 + atomic draft guard
def test_smtp_retry_reacquires_sending_guard_and_draft_edit_blocks_sending(audit_session_factory) -> None:
    call_count = 0

    def flaky_then_ok(_to: str, _sub: str, _body: str) -> None:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise EmailDeliveryError("Pre-submit transient timeout.", retryable=True, uncertain=False)

    cfg = Settings(email_mode="smtp")
    with audit_session_factory() as db:
        with patch(
            "backend.app.services.workflow_service.mark_email_sending",
            wraps=__import__("backend.app.services.lead_service", fromlist=["mark_email_sending"]).mark_email_sending,
        ) as spy_mark_sending:
            lead = process_lead_submission(
                db=db,
                payload=LeadCreate(**_sample_payload()),
                analyzer=lambda _c, _s, _e: _sample_ai(),
                email_sender=flaky_then_ok,
                app_settings=cfg,
                sleep_fn=lambda _s: None,
            )
            assert lead.email_status == EmailStatus.SENT.value
            assert call_count == 2
            assert spy_mark_sending.call_count == 2

            # Atomic draft guard refuses edits/approval once SENT or SENDING
            with pytest.raises(EmailDeliveryError):
                record_human_approval_draft(db, lead, "New Subject", "New Body", approve=True)


# 3. Follow-up Timing: get_admin_stats separates overdue vs upcoming using UTC timestamps
def test_get_admin_stats_distinguishes_overdue_and_upcoming_follow_ups(audit_session_factory) -> None:
    now_utc = datetime.now(timezone.utc)
    with audit_session_factory() as db:
        overdue = Lead(
            customer_name="Overdue User",
            email="overdue@example.com",
            company_name="Overdue Co",
            service_required=ServiceCategory.IT_CONSULTING.value,
            enquiry_description="Overdue follow-up.",
            follow_up_needed=True,
            follow_up_due_at=now_utc - timedelta(hours=2),
            duplicate_fingerprint="fp-overdue",
        )
        upcoming = Lead(
            customer_name="Upcoming User",
            email="upcoming@example.com",
            company_name="Upcoming Co",
            service_required=ServiceCategory.IT_CONSULTING.value,
            enquiry_description="Upcoming follow-up.",
            follow_up_needed=True,
            follow_up_due_at=now_utc + timedelta(hours=12),
            duplicate_fingerprint="fp-upcoming",
        )
        db.add_all([overdue, upcoming])
        db.commit()

        stats = get_admin_stats(db, smtp_configured=False, email_mode="draft")
        assert stats["follow_ups_due"] == 1
        assert stats["follow_ups_upcoming"] == 1


# 4. Duplicate Configuration: DUPLICATE_WINDOW_HOURS removed from .env.example
def test_env_example_does_not_contain_unused_duplicate_window_hours() -> None:
    content = Path(".env.example").read_text(encoding="utf-8")
    assert "DUPLICATE_WINDOW_HOURS" not in content


# 5. Secret Scanner: falls back to workspace scan when git metadata is unavailable
def test_check_secrets_falls_back_when_git_unavailable(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env.example").write_text("GEMINI_API_KEY=your_key_here\n", encoding="utf-8")
    dummy_key = "AIza" + "SyD123456789012345678901234567890"
    (tmp_path / "leaked.py").write_text(f'TOKEN = "{dummy_key}"\n', encoding="utf-8")

    with patch(
        "scripts.check_secrets.subprocess.check_output",
        side_effect=subprocess.CalledProcessError(128, ["git", "ls-files"]),
    ):
        exit_code = check_secrets.main()
    assert exit_code == 1


# 6. Additional Hardening: SQLite FK pragma, SSLContext on SMTP TLS, sanitized 422 without raw input
def test_hardening_sqlite_fk_ssl_context_and_sanitized_422(audit_session_factory) -> None:
    # 6a. SQLite foreign key enforcement active
    with audit_session_factory() as db:
        fk_enabled = db.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk_enabled == 1

    # 6b. SMTP TLS passes ssl.SSLContext
    cfg = Settings(
        email_mode="smtp",
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_username="bot@example.com",
        smtp_password="secret",
        smtp_use_tls=True,
        smtp_use_ssl=False,
    )
    server_mock = MagicMock()
    ctx_mock = MagicMock()
    ctx_mock.__enter__.return_value = server_mock
    with patch("backend.app.services.email_service.smtplib.SMTP", return_value=ctx_mock):
        send_email_via_smtp("user@example.com", "Hello", "Body", app_settings=cfg)
    _, kwargs = server_mock.starttls.call_args
    assert isinstance(kwargs.get("context"), ssl.SSLContext)

    # 6c. Public 422 does not echo raw submitted input
    with _make_client(audit_session_factory, lambda *_: None, cfg) as client:
        secret_like_input = "SENSITIVE_RAW_INPUT_VALUE"
        resp = client.post(
            "/api/leads",
            json=_sample_payload(email=secret_like_input),
        )
        assert resp.status_code == 422
        assert secret_like_input not in resp.text
        for err in resp.json()["detail"]:
            assert "input" not in err
    app.dependency_overrides.clear()
