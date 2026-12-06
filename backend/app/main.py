"""Minimal FastAPI application entry point for LeadFlow AI (Phase 1)."""

from fastapi import FastAPI

app = FastAPI(
    title="LeadFlow AI",
    description=(
        "AI-Powered Business Lead Management & Automated Follow-up System. "
        "Phase 1 provides the foundational API skeleton and health checks."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


@app.get("/", tags=["Health"])
def read_root() -> dict[str, str]:
    """Return a basic status message confirming the API is running."""
    return {"message": "LeadFlow AI is running"}


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Return the service health status."""
    return {"status": "healthy"}
