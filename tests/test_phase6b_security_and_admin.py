"""Phase 6B tests for public/admin separation, operator auth, approval rules, stats, and DB migration."""

from collections.abc import Generator
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from backend.app.api.leads import get_sleep_fn
from backend.app.core.auth import get_app_settings
from backend.app.core.config import Settings
from backend.app.core.constants import (
    EmailStatus,
    LeadCategory,
    LeadPriority,
    ServiceCategory,
)
from backend.app.core.database import Base, _ensure_sqlite_schema_compatibility, get_db
from backend.app.main import app
from backend.app.models.lead import Lead
from backend.app.schemas.ai import AIAnalysis
from backend.app.services.ai_service import get_lead_analyzer
from backend.app.services.email_service import get_email_sender

ADMIN_TOKEN = "secure-local-operator-token"
ADMIN_HEADERS = {"X-Admin-Token": ADMIN_TOKEN}


@pytest.fixture()
def test_session_factory(tmp_path):
    db_path = tmp_path / "test_phase6b.db"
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
    analyzer_fn=None,
    email_sender_fn=None,
    app_settings: Settings | None = None,
) -> TestClient:
    def override_get_db() -> Generator[Session, None, None]:
        db = test_session_factory()
        try:
            yield db
        finally:
            db.close()

    def default_analyzer(_c: str, _s: str, _e: str) -> AIAnalysis:
        return AIAnalysis(
            requested_service=ServiceCategory.WEB_DEVELOPMENT,
            lead_category=LeadCategory.NEW_PROJECT,
            priority=LeadPriority.HIGH,
            priority_reason="Clear scope with budget.",
            primary_requirements=["Web portal"],
            summary="Company seeks a web portal.",
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_lead_analyzer] = lambda: (analyzer_fn or default_analyzer)
    app.dependency_overrides[get_email_sender] = lambda: (email_sender_fn or (lambda *_: None))
    app.dependency_overrides[get_app_settings] = lambda: (
        app_settings or Settings(email_mode="draft", admin_token=ADMIN_TOKEN)
    )
    app.dependency_overrides[get_sleep_fn] = lambda: (lambda _s: None)
    return TestClient(app)


def _sample_payload(**overrides) -> dict:
    data = {
        "customer_name": "Kiran Rao",
        "email": "kiran.rao@example.com",
        "company_name": "BrightPath Tech",
        "service_required": ServiceCategory.WEB_DEVELOPMENT.value,
        "enquiry_description": "Need a customer portal with INR 8 lakh budget.",
    }
    data.update(overrides)
    return data


# 1 & 2: Administrative authentication & unauthorized API access blocked
def test_admin_endpoints_reject_unauthenticated_requests(test_session_factory) -> None:
    with _make_client(test_session_factory) as client:
        # Public GET /api/leads is removed (405 Method Not Allowed)
        assert client.get("/api/leads").status_code == 405

        protected_gets = [
            "/api/admin/stats",
            "/api/admin/leads",
            "/api/admin/leads/1",
            "/api/admin/leads/1/email-attempts",
            "/api/admin/follow-ups",
            "/api/admin/interrupted",
        ]
        for path in protected_gets:
            assert client.get(path).status_code == 401
            assert client.get(path, headers={"X-Admin-Token": "wrong"}).status_code == 401

        protected_posts = [
            ("/api/admin/auth/verify", None),
            ("/api/admin/leads/1/approve-email", {"approve": True}),
            ("/api/admin/leads/1/follow-up", {"follow_up_needed": False}),
            ("/api/admin/leads/1/retry", None),
        ]
        for path, body in protected_posts:
            resp = client.post(path, json=body) if body else client.post(path)
            assert resp.status_code == 401

        # Valid Bearer or X-Admin-Token succeeds
        assert client.post("/api/admin/auth/verify", headers=ADMIN_HEADERS).status_code == 200
        assert (
            client.post(
                "/api/admin/auth/verify",
                headers={"Authorization": f"Bearer {ADMIN_TOKEN}"},
            ).status_code
            == 200
        )
    app.dependency_overrides.clear()


def test_unconfigured_server_admin_token_fails_closed_with_503(test_session_factory) -> None:
    cfg = Settings(admin_token="")
    with _make_client(test_session_factory, app_settings=cfg) as client:
        resp = client.get("/api/admin/leads", headers=ADMIN_HEADERS)
        assert resp.status_code == 503
    app.dependency_overrides.clear()


# 3: Public submission response privacy
def test_public_submission_hides_internal_ai_and_draft_data(test_session_factory) -> None:
    with _make_client(test_session_factory) as client:
        resp = client.post("/api/leads", json=_sample_payload())
        assert resp.status_code == 201
        ack = resp.json()
        assert set(ack.keys()) == {"id", "message", "submitted_at"}
        for hidden_key in (
            "priority",
            "lead_category",
            "summary",
            "email_subject",
            "email_body",
            "processing_status",
            "email_status",
        ):
            assert hidden_key not in ack
    app.dependency_overrides.clear()


# 4: Dashboard statistics count ALL DB records, not just current page
def test_admin_stats_reflect_all_database_records(test_session_factory) -> None:
    with _make_client(test_session_factory) as client:
        for idx in range(3):
            client.post(
                "/api/leads",
                json=_sample_payload(enquiry_description=f"Unique portal enquiry #{idx}"),
            )

        # Page size 1 should still show total=3 in stats
        page1 = client.get("/api/admin/leads?limit=1&offset=0", headers=ADMIN_HEADERS).json()
        assert len(page1["items"]) == 1
        assert page1["total"] == 3

        stats = client.get("/api/admin/stats", headers=ADMIN_HEADERS).json()
        assert stats["total_leads"] == 3
        assert stats["priority_counts"]["High"] == 3
        assert stats["email_status_counts"]["DRAFT"] == 3
        assert stats["follow_ups_due"] == 0
        assert stats["follow_ups_upcoming"] == 3
        assert stats["smtp_configured"] is False
    app.dependency_overrides.clear()


# 5, 6, 7: Approval persistence, editing invalidates approval, duplicate send prevention
def test_approval_persistence_invalidation_and_duplicate_send_prevention(test_session_factory) -> None:
    sent = []

    def mock_sender(to_email: str, subject: str, body: str) -> None:
        sent.append((to_email, subject, body))

    with _make_client(test_session_factory, email_sender_fn=mock_sender) as client:
        lead_id = client.post("/api/leads", json=_sample_payload()).json()["id"]

        # Approve draft
        approved = client.post(
            f"/api/admin/leads/{lead_id}/approve-email",
            json={"subject": "Sub 1", "body": "Body 1", "approve": True, "send_immediately": False},
            headers=ADMIN_HEADERS,
        ).json()
        assert approved["email_approved"] is True
        assert approved["email_approved_at"] is not None

        # Edit without explicit approval -> invalidates prior approval
        edited = client.post(
            f"/api/admin/leads/{lead_id}/approve-email",
            json={"subject": "Sub 2", "body": "Body 2", "approve": False, "send_immediately": False},
            headers=ADMIN_HEADERS,
        ).json()
        assert edited["email_approved"] is False
        assert edited["email_approved_at"] is None

        # Attempt to send without explicit approval -> rejected (400)
        unapproved_send = client.post(
            f"/api/admin/leads/{lead_id}/approve-email",
            json={"approve": False, "send_immediately": True},
            headers=ADMIN_HEADERS,
        )
        assert unapproved_send.status_code == 400
        assert len(sent) == 0

        # Explicit approve + send -> SENT
        sent_resp = client.post(
            f"/api/admin/leads/{lead_id}/approve-email",
            json={"approve": True, "send_immediately": True},
            headers=ADMIN_HEADERS,
        )
        assert sent_resp.status_code == 200
        assert sent_resp.json()["email_status"] == EmailStatus.SENT.value
        assert len(sent) == 1

        # Second send attempt on SENT lead -> 409 Conflict (duplicate send prevented)
        dup_send = client.post(
            f"/api/admin/leads/{lead_id}/approve-email",
            json={"approve": True, "send_immediately": True},
            headers=ADMIN_HEADERS,
        )
        assert dup_send.status_code == 409
        assert len(sent) == 1
    app.dependency_overrides.clear()


# 7b: Manual retry cannot bypass approval on FAILED email
def test_manual_retry_cannot_bypass_email_approval(test_session_factory) -> None:
    with _make_client(test_session_factory) as client:
        lead_id = client.post("/api/leads", json=_sample_payload()).json()["id"]
        with test_session_factory() as db:
            row = db.get(Lead, lead_id)
            row.email_status = EmailStatus.FAILED.value
            row.email_approved = False
            db.commit()

        retry_resp = client.post(f"/api/admin/leads/{lead_id}/retry", headers=ADMIN_HEADERS)
        assert retry_resp.status_code == 400
        assert "approved" in retry_resp.json()["detail"].lower()
    app.dependency_overrides.clear()


# 8 & 9: Follow-up timing and reminder resolution
def test_follow_up_timing_and_resolution(test_session_factory) -> None:
    cfg = Settings(email_mode="draft", admin_token=ADMIN_TOKEN, follow_up_after_hours=24)
    with _make_client(test_session_factory, app_settings=cfg) as client:
        lead_id = client.post("/api/leads", json=_sample_payload()).json()["id"]
        lead = client.get(f"/api/admin/leads/{lead_id}", headers=ADMIN_HEADERS).json()
        assert lead["follow_up_needed"] is True
        assert lead["follow_up_due_at"] is not None
        assert lead["follow_up_resolved_at"] is None

        due = datetime.fromisoformat(lead["follow_up_due_at"])
        created = datetime.fromisoformat(lead["created_at"])
        diff_hours = (due - created).total_seconds() / 3600
        assert 23.9 <= diff_hours <= 24.1

        resolved = client.post(
            f"/api/admin/leads/{lead_id}/follow-up",
            json={"follow_up_needed": False},
            headers=ADMIN_HEADERS,
        ).json()
        assert resolved["follow_up_needed"] is False
        assert resolved["follow_up_resolved_at"] is not None
    app.dependency_overrides.clear()


# 10: Existing database compatibility (ALTER TABLE migration preserves legacy rows)
def test_sqlite_migration_preserves_existing_legacy_rows(tmp_path, monkeypatch) -> None:
    db_path = tmp_path / "legacy_schema.db"
    legacy_url = f"sqlite:///{db_path}"
    engine = create_engine(legacy_url, connect_args={"check_same_thread": False})

    # Create a minimal Phase 2-style leads table missing Phase 6B columns
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE leads ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "customer_name VARCHAR(100) NOT NULL, "
                "email VARCHAR(254) NOT NULL, "
                "company_name VARCHAR(150) NOT NULL, "
                "service_required VARCHAR(100) NOT NULL, "
                "enquiry_description TEXT NOT NULL, "
                "processing_status VARCHAR(30) NOT NULL DEFAULT 'PENDING', "
                "email_status VARCHAR(20) NOT NULL DEFAULT 'PENDING', "
                "duplicate_fingerprint VARCHAR(64) NOT NULL UNIQUE, "
                "retry_count INTEGER NOT NULL DEFAULT 0, "
                "created_at DATETIME NOT NULL, "
                "updated_at DATETIME NOT NULL)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO leads (customer_name, email, company_name, service_required, "
                "enquiry_description, duplicate_fingerprint, created_at, updated_at) "
                "VALUES ('Old User', 'old@example.com', 'Old Co', 'Other', 'Legacy', 'fp-old', "
                "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            )
        )

    import backend.app.core.database as db_mod
    monkeypatch.setattr(db_mod, "engine", engine)
    monkeypatch.setattr(db_mod, "settings", Settings(database_url=legacy_url))
    _ensure_sqlite_schema_compatibility()

    with engine.connect() as conn:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(leads)")).fetchall()}
        assert "email_approved" in cols
        assert "follow_up_due_at" in cols
        assert "follow_up_resolved_at" in cols
        count = conn.execute(text("SELECT COUNT(*) FROM leads")).scalar()
        assert count == 1

    engine.dispose()


def test_atomic_mark_email_sending_prevents_concurrent_duplicate_send(test_session_factory) -> None:
    from backend.app.services.email_service import EmailDeliveryError
    from backend.app.services.lead_service import mark_email_sending

    with test_session_factory() as db:
        lead = Lead(
            customer_name="Concurrent User",
            email="conc@example.com",
            company_name="Concurrent Co",
            service_required=ServiceCategory.WEB_DEVELOPMENT.value,
            enquiry_description="Test concurrent send lock",
            email_status=EmailStatus.DRAFT.value,
            duplicate_fingerprint="fp-concurrent-lock",
        )
        db.add(lead)
        db.commit()
        db.refresh(lead)

        # First transition succeeds
        mark_email_sending(db, lead)
        assert lead.email_status == EmailStatus.SENDING.value

        # Second concurrent transition fails atomically
        with pytest.raises(EmailDeliveryError, match="Concurrent or duplicate"):
            mark_email_sending(db, lead)
