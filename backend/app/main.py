"""FastAPI application entry point for LeadFlow AI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.admin import router as admin_router
from backend.app.api.leads import router as leads_router
from backend.app.core.config import settings
from backend.app.core.database import init_db
from backend.app.core.logging_config import configure_logging, get_logger

logger = get_logger("main")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Configure logging and initialize database tables on application startup."""
    configure_logging()
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    description=(
        "AI-Powered Business Lead Management & Automated Follow-up System. "
        "Provides lead capture, validation, SQLite persistence, Gemini AI analysis, "
        "email draft/SMTP delivery, bounded retries, follow-up reminders, and human approval."
    ),
    version="0.6.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

allowed_origins = [
    origin.strip()
    for origin in settings.cors_origins.split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Log sanitized field-level validation failures without exposing raw input values."""
    fields = [
        ".".join(str(part) for part in err.get("loc", []))
        for err in exc.errors()
    ]
    logger.warning(
        "stage=validation event=input_rejected path=%s fields=%s",
        request.url.path,
        fields,
    )
    sanitized_errors = [
        {
            "type": err.get("type"),
            "loc": err.get("loc"),
            "msg": err.get("msg"),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(sanitized_errors)},
    )


app.include_router(leads_router)
app.include_router(admin_router)


@app.get("/", tags=["Health"])
def read_root() -> dict[str, str]:
    """Return a basic status message confirming the API is running."""
    return {"message": "LeadFlow AI is running"}


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Return the service health status."""
    return {"status": "healthy"}
