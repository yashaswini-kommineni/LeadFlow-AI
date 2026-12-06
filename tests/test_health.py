"""Phase 1 tests for the minimal FastAPI application."""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_read_root() -> None:
    """GET / should return HTTP 200 and the expected running message."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "LeadFlow AI is running"}


def test_health_check() -> None:
    """GET /health should return HTTP 200 and healthy status."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_swagger_docs_accessible() -> None:
    """GET /docs and GET /openapi.json should be accessible."""
    docs_response = client.get("/docs")
    assert docs_response.status_code == 200

    openapi_response = client.get("/openapi.json")
    assert openapi_response.status_code == 200
    assert openapi_response.json()["info"]["title"] == "LeadFlow AI"
