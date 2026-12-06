"""FastAPI application entry point for LeadFlow AI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.app.api.leads import router as leads_router
from backend.app.core.config import settings
from backend.app.core.database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables on application startup."""
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    description=(
        "AI-Powered Business Lead Management & Automated Follow-up System. "
        "Phase 2 provides lead capture, validation, SQLite persistence, "
        "lead retrieval, and duplicate detection."
    ),
    version="0.2.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.include_router(leads_router)


@app.get("/", tags=["Health"])
def read_root() -> dict[str, str]:
    """Return a basic status message confirming the API is running."""
    return {"message": "LeadFlow AI is running"}


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Return the service health status."""
    return {"status": "healthy"}
