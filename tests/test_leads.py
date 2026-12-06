"""Phase 2 automated tests for lead capture, validation, persistence, and duplicate protection."""

from collections.abc import Generator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.auth import get_app_settings
from backend.app.core.config import Settings
from backend.app.core.constants import EmailStatus, ProcessingStatus, ServiceCategory
from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.models.lead import Lead
from backend.app.services.ai_service import AIAnalysisError, get_lead_analyzer
from backend.app.services.lead_service import DuplicateLeadError, create_lead

ADMIN_HEADERS = {"X-Admin-Token": "test-admin-token"}


@pytest.fixture()
def test_session_factory(tmp_path):
    """Create an isolated temporary SQLite database for each test."""
    db_path = tmp_path / "test_leadflow.db"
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


@pytest.fixture()
def client(test_session_factory) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated temporary database."""

    def override_get_db() -> Generator[Session, None, None]:
        db = test_session_factory()
        try:
            yield db
        finally:
            db.close()

    def disabled_analyzer(company_name: str, service_required: str, enquiry_description: str):
        raise AIAnalysisError("AI disabled in isolated Phase 2 persistence tests.")

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_lead_analyzer] = lambda: disabled_analyzer
    app.dependency_overrides[get_app_settings] = lambda: Settings(
        email_mode="draft",
        admin_token="test-admin-token",
    )
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _valid_payload(**overrides) -> dict:
    """Return a fictional valid lead payload for testing."""
    data = {
        "customer_name": "Aarav Sharma",
        "email": "aarav.sharma@example.com",
        "company_name": "Horizon Logistics Pvt Ltd",
        "service_required": ServiceCategory.MOBILE_APPLICATION_DEVELOPMENT.value,
        "enquiry_description": "We need a delivery tracking mobile app for drivers.",
    }
    data.update(overrides)
    return data


def _count_leads(session_factory) -> int:
    """Return the exact number of rows in the leads table."""
    with session_factory() as db:
        return db.scalar(select(func.count()).select_from(Lead)) or 0


# 1. Valid lead submission + 15. Original enquiry preserved + 16. AI fields remain null
def test_valid_lead_submission_preserves_original_and_leaves_ai_null(client, test_session_factory) -> None:
    exact_enquiry = "  Need a driver   tracking app.\nBudget: INR 8 lakh.  "
    payload = _valid_payload(enquiry_description=exact_enquiry)

    response = client.post("/api/leads", json=payload)
    assert response.status_code == 201
    ack = response.json()
    assert ack["id"] >= 1
    assert "Aarav Sharma" in ack["message"]

    admin_resp = client.get(f"/api/admin/leads/{ack['id']}", headers=ADMIN_HEADERS)
    assert admin_resp.status_code == 200
    body = admin_resp.json()
    assert body["id"] >= 1
    assert body["customer_name"] == "Aarav Sharma"
    assert body["email"] == "aarav.sharma@example.com"
    assert body["company_name"] == "Horizon Logistics Pvt Ltd"
    assert body["service_required"] == "Mobile Application Development"
    assert body["enquiry_description"] == exact_enquiry
    assert body["processing_status"] == ProcessingStatus.MANUAL_REVIEW.value
    assert body["email_status"] == EmailStatus.DRAFT.value
    assert body["retry_count"] == 0
    assert "duplicate_fingerprint" not in body

    # AI fields must remain null before Phase 3 AI analysis
    assert body["requested_service"] is None
    assert body["lead_category"] is None
    assert body["priority"] is None
    assert body["priority_reason"] is None
    assert body["primary_requirements"] is None
    assert body["summary"] is None
    assert _count_leads(test_session_factory) == 1


# 2. Missing customer name
def test_missing_customer_name_rejected_without_db_write(client, test_session_factory) -> None:
    payload = _valid_payload()
    del payload["customer_name"]

    response = client.post("/api/leads", json=payload)
    assert response.status_code == 422
    assert any("customer_name" in err["loc"] for err in response.json()["detail"])
    assert _count_leads(test_session_factory) == 0


# 3. Missing email
def test_missing_email_rejected_without_db_write(client, test_session_factory) -> None:
    payload = _valid_payload()
    del payload["email"]

    response = client.post("/api/leads", json=payload)
    assert response.status_code == 422
    assert any("email" in err["loc"] for err in response.json()["detail"])
    assert _count_leads(test_session_factory) == 0


# 4. Invalid email address
def test_invalid_email_rejected_without_db_write(client, test_session_factory) -> None:
    payload = _valid_payload(email="not-an-email")

    response = client.post("/api/leads", json=payload)
    assert response.status_code == 422
    assert any("email" in err["loc"] for err in response.json()["detail"])
    assert _count_leads(test_session_factory) == 0


# 5. Empty company name
def test_empty_company_name_rejected_without_db_write(client, test_session_factory) -> None:
    payload = _valid_payload(company_name="   ")

    response = client.post("/api/leads", json=payload)
    assert response.status_code == 422
    assert any("company_name" in err["loc"] for err in response.json()["detail"])
    assert _count_leads(test_session_factory) == 0


# 6. Whitespace-only enquiry
def test_whitespace_only_enquiry_rejected_without_db_write(client, test_session_factory) -> None:
    payload = _valid_payload(enquiry_description="   \n\t  ")

    response = client.post("/api/leads", json=payload)
    assert response.status_code == 422
    assert any("enquiry_description" in err["loc"] for err in response.json()["detail"])
    assert _count_leads(test_session_factory) == 0


# 7. Unsupported service category
def test_unsupported_service_category_rejected_without_db_write(client, test_session_factory) -> None:
    payload = _valid_payload(service_required="Blockchain Magic")

    response = client.post("/api/leads", json=payload)
    assert response.status_code == 422
    assert any("service_required" in err["loc"] for err in response.json()["detail"])
    assert _count_leads(test_session_factory) == 0


# 8. Enquiry exceeding maximum length (> 5000 chars)
def test_enquiry_exceeding_max_length_rejected_without_db_write(client, test_session_factory) -> None:
    payload = _valid_payload(enquiry_description="x" * 5001)

    response = client.post("/api/leads", json=payload)
    assert response.status_code == 422
    assert any("enquiry_description" in err["loc"] for err in response.json()["detail"])
    assert _count_leads(test_session_factory) == 0


# 9. Duplicate submission (including case/whitespace variations)
def test_duplicate_submission_returns_409(client, test_session_factory) -> None:
    first = _valid_payload()
    second = _valid_payload(
        customer_name="  aarav   sharma ",
        email="AARAV.SHARMA@example.com",
        enquiry_description="We   need a delivery tracking mobile app for drivers. ",
    )

    resp1 = client.post("/api/leads", json=first)
    assert resp1.status_code == 201

    resp2 = client.post("/api/leads", json=second)
    assert resp2.status_code == 409
    assert "already been submitted" in resp2.json()["detail"]
    assert _count_leads(test_session_factory) == 1


# 10. Different enquiries from the same customer remain valid
def test_different_enquiry_from_same_customer_succeeds(client, test_session_factory) -> None:
    first = _valid_payload(enquiry_description="Need a driver mobile app.")
    second = _valid_payload(enquiry_description="Also need a web admin portal.")

    assert client.post("/api/leads", json=first).status_code == 201
    assert client.post("/api/leads", json=second).status_code == 201
    assert _count_leads(test_session_factory) == 2


# 11. Retrieve all leads (empty and populated)
def test_list_leads_empty_and_populated(client) -> None:
    empty_resp = client.get("/api/admin/leads", headers=ADMIN_HEADERS)
    assert empty_resp.status_code == 200
    assert empty_resp.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}

    client.post("/api/leads", json=_valid_payload(enquiry_description="First enquiry"))
    client.post("/api/leads", json=_valid_payload(enquiry_description="Second enquiry"))

    list_resp = client.get("/api/admin/leads?limit=1&offset=0", headers=ADMIN_HEADERS)
    assert list_resp.status_code == 200
    data = list_resp.json()
    assert data["total"] == 2
    assert data["limit"] == 1
    assert data["offset"] == 0
    assert len(data["items"]) == 1
    assert data["items"][0]["enquiry_description"] == "Second enquiry"


# 12. Retrieve an existing lead
def test_retrieve_existing_lead(client) -> None:
    created = client.post("/api/leads", json=_valid_payload()).json()
    lead_id = created["id"]

    resp = client.get(f"/api/admin/leads/{lead_id}", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    assert resp.json()["id"] == lead_id
    assert resp.json()["customer_name"] == "Aarav Sharma"


# 13. Retrieve a nonexistent lead
def test_retrieve_nonexistent_lead_returns_404(client) -> None:
    resp = client.get("/api/admin/leads/99999", headers=ADMIN_HEADERS)
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


# 14. Database failure without false success
def test_database_failure_returns_503_and_rolls_back(test_session_factory) -> None:
    mock_db = MagicMock(spec=Session)
    mock_db.scalar.return_value = None
    mock_db.commit.side_effect = OperationalError("INSERT", {}, Exception("disk I/O error"))

    def override_failing_db() -> Generator[Session, None, None]:
        yield mock_db

    app.dependency_overrides[get_db] = override_failing_db
    try:
        with TestClient(app) as failing_client:
            resp = failing_client.post("/api/leads", json=_valid_payload())
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 503
    assert "not" in resp.json()["detail"].lower() or "unable" in resp.json()["detail"].lower()
    assert "retry" in resp.json()["detail"].lower()
    mock_db.rollback.assert_called_once()


# 17. Duplicate prevention enforced by database unique constraint
def test_duplicate_prevention_enforced_by_database_constraint(test_session_factory) -> None:
    with test_session_factory() as db:
        lead1 = Lead(
            customer_name="Priya Nair",
            email="priya@example.com",
            company_name="Example Corp",
            service_required=ServiceCategory.WEB_DEVELOPMENT.value,
            enquiry_description="Build a company website.",
            duplicate_fingerprint="fixed-sha256-fingerprint-for-constraint-test",
        )
        db.add(lead1)
        db.commit()

        # Attempt to insert another row with the exact same duplicate_fingerprint directly
        lead2 = Lead(
            customer_name="Priya Nair",
            email="priya@example.com",
            company_name="Example Corp",
            service_required=ServiceCategory.WEB_DEVELOPMENT.value,
            enquiry_description="Build a company website.",
            duplicate_fingerprint="fixed-sha256-fingerprint-for-constraint-test",
        )
        db.add(lead2)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
