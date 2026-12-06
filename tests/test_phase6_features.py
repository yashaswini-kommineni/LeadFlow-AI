"""Phase 6 automated tests for filtering, follow-up reminders, human email approval, and manual retry."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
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
from backend.app.models.lead import Lead
from backend.app.schemas.ai import AIAnalysis
from backend.app.services.ai_service import AIAnalysisError, get_lead_analyzer
from backend.app.services.email_service import EmailDeliveryError, get_email_sender

ADMIN_HEADERS = {"X-Admin-Token": "test-admin-token"}


@pytest.fixture()
def test_session_factory(tmp_path):
    db_path = tmp_path / "test_phase6.db"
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
    app.dependency_overrides[get_sleep_fn] = lambda: (lambda _s: None)
    return TestClient(app)


def _sample_payload(**overrides) -> dict:
    data = {
        "customer_name": "Asha Verma",
        "email": "asha.verma@example.com",
        "company_name": "CloudNine Retail",
        "service_required": ServiceCategory.WEB_DEVELOPMENT.value,
        "enquiry_description": "Need an e-commerce portal with budget INR 10 lakh.",
    }
    data.update(overrides)
    return data


def _analysis(
    priority: LeadPriority = LeadPriority.HIGH,
    category: LeadCategory = LeadCategory.NEW_PROJECT,
) -> AIAnalysis:
    return AIAnalysis(
        requested_service=ServiceCategory.WEB_DEVELOPMENT,
        lead_category=category,
        priority=priority,
        priority_reason="Test reason",
        primary_requirements=["E-commerce portal"],
        summary="CloudNine Retail seeks an e-commerce portal.",
    )


def test_dashboard_filters_and_follow_up_reminders(test_session_factory) -> None:
    def analyzer(_c: str, _s: str, desc: str) -> AIAnalysis:
        if "spam" in desc.lower():
            return _analysis(priority=LeadPriority.LOW, category=LeadCategory.SPAM_OR_IRRELEVANT)
        return _analysis(priority=LeadPriority.HIGH, category=LeadCategory.NEW_PROJECT)

    cfg = Settings(email_mode="draft")
    with _make_client(test_session_factory, analyzer, lambda *_: None, cfg) as client:
        r1 = client.post("/api/leads", json=_sample_payload())
        r2 = client.post(
            "/api/leads",
            json=_sample_payload(
                customer_name="Spam Bot",
                email="spam@example.com",
                enquiry_description="Buy spam backlinks",
            ),
        )
        assert r1.status_code == 201 and r2.status_code == 201
        l1 = client.get(f"/api/admin/leads/{r1.json()['id']}", headers=ADMIN_HEADERS).json()
        l2 = client.get(f"/api/admin/leads/{r2.json()['id']}", headers=ADMIN_HEADERS).json()
        assert l1["follow_up_needed"] is True
        assert l2["follow_up_needed"] is False

        # Filter by priority=High & search=CloudNine
        filtered = client.get("/api/admin/leads?priority=High&search=CloudNine", headers=ADMIN_HEADERS).json()
        assert filtered["total"] == 1
        assert filtered["items"][0]["customer_name"] == "Asha Verma"

        # Follow-ups endpoint excludes spam
        follow_ups = client.get("/api/admin/follow-ups", headers=ADMIN_HEADERS).json()
        assert len(follow_ups) == 1
        assert follow_ups[0]["id"] == l1["id"]

        # Resolve follow-up reminder manually
        resolved = client.post(
            f"/api/admin/leads/{l1['id']}/follow-up",
            json={"follow_up_needed": False},
            headers=ADMIN_HEADERS,
        )
        assert resolved.status_code == 200
        assert resolved.json()["follow_up_needed"] is False
        assert resolved.json()["follow_up_resolved_at"] is not None
        assert client.get("/api/admin/follow-ups", headers=ADMIN_HEADERS).json() == []
    app.dependency_overrides.clear()


def test_human_approval_workflow_edit_and_send(test_session_factory) -> None:
    sent = []

    def mock_sender(to_email: str, subject: str, body: str) -> None:
        sent.append((to_email, subject, body))

    cfg = Settings(email_mode="draft")
    with _make_client(test_session_factory, lambda *_: _analysis(), mock_sender, cfg) as client:
        lead_id = client.post("/api/leads", json=_sample_payload()).json()["id"]

        # Approve edits without sending immediately
        draft_edit = client.post(
            f"/api/admin/leads/{lead_id}/approve-email",
            json={
                "subject": "Approved Subject",
                "body": "Approved custom body",
                "approve": True,
                "send_immediately": False,
            },
            headers=ADMIN_HEADERS,
        )
        assert draft_edit.status_code == 200
        assert draft_edit.json()["email_subject"] == "Approved Subject"
        assert draft_edit.json()["email_approved"] is True
        assert draft_edit.json()["email_status"] == EmailStatus.DRAFT.value
        assert len(sent) == 0

        # Approve and send immediately via SMTP
        sent_resp = client.post(
            f"/api/admin/leads/{lead_id}/approve-email",
            json={"approve": True, "send_immediately": True},
            headers=ADMIN_HEADERS,
        )
        assert sent_resp.status_code == 200
        assert sent_resp.json()["email_status"] == EmailStatus.SENT.value
        assert sent_resp.json()["follow_up_needed"] is False
        assert len(sent) == 1

        attempts = client.get(f"/api/admin/leads/{lead_id}/email-attempts", headers=ADMIN_HEADERS).json()
        assert [a["outcome"] for a in attempts] == ["DRAFT", "APPROVED", "APPROVED", "SENT"]
    app.dependency_overrides.clear()


def test_manual_retry_recovers_manual_review_and_failed_email(test_session_factory) -> None:
    state = {"ai_fail": True, "smtp_fail": True}

    def analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        if state["ai_fail"]:
            raise AIAnalysisError("Temporary failure", retryable=False)
        return _analysis()

    def sender(_to: str, _sub: str, _body: str) -> None:
        if state["smtp_fail"]:
            raise EmailDeliveryError("SMTP auth failed", retryable=False)

    cfg = Settings(email_mode="smtp")
    with _make_client(test_session_factory, analyzer, sender, cfg) as client:
        lead_id = client.post("/api/leads", json=_sample_payload()).json()["id"]
        lead = client.get(f"/api/admin/leads/{lead_id}", headers=ADMIN_HEADERS).json()
        assert lead["processing_status"] == ProcessingStatus.MANUAL_REVIEW.value
        assert lead["email_status"] == EmailStatus.FAILED.value

        # Retry AI analysis -> becomes ANALYZED + DRAFT
        state["ai_fail"] = False
        retried_ai = client.post(f"/api/admin/leads/{lead_id}/retry", headers=ADMIN_HEADERS).json()
        assert retried_ai["processing_status"] == ProcessingStatus.ANALYZED.value
        assert retried_ai["summary"] is not None

        # Simulate approved FAILED email and retry SMTP -> SENT
        state["smtp_fail"] = False
        with test_session_factory() as db:
            row = db.get(Lead, lead_id)
            row.email_status = EmailStatus.FAILED.value
            row.email_approved = True
            db.commit()

        retried_email = client.post(f"/api/admin/leads/{lead_id}/retry", headers=ADMIN_HEADERS).json()
        assert retried_email["email_status"] == EmailStatus.SENT.value
    app.dependency_overrides.clear()


def test_cors_allows_vite_dev_origin(test_session_factory) -> None:
    with _make_client(test_session_factory, lambda *_: _analysis(), lambda *_: None, Settings()) as client:
        resp = client.get("/health", headers={"Origin": "http://localhost:5173"})
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
    app.dependency_overrides.clear()
