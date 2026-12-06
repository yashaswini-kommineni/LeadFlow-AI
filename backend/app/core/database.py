"""SQLAlchemy database engine, session management, and safe initialization."""

from collections.abc import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.core.config import settings


def _build_engine():
    """Create the SQLAlchemy engine using the configured DATABASE_URL."""
    connect_args = {}
    if settings.database_url.startswith("sqlite"):
        # Required for SQLite when used across FastAPI request threads.
        connect_args = {"check_same_thread": False}
    eng = create_engine(settings.database_url, connect_args=connect_args)
    if settings.database_url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return eng


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Modern SQLAlchemy 2.0 declarative base for ORM models."""


def _ensure_sqlite_schema_compatibility() -> None:
    """Safely add any missing nullable columns to existing SQLite tables without data loss."""
    if not settings.database_url.startswith("sqlite"):
        return
    expected_lead_columns = {
        "email_subject": "VARCHAR(255)",
        "email_body": "TEXT",
        "email_approved": "BOOLEAN NOT NULL DEFAULT 0",
        "email_approved_at": "DATETIME",
        "follow_up_needed": "BOOLEAN NOT NULL DEFAULT 0",
        "follow_up_due_at": "DATETIME",
        "follow_up_resolved_at": "DATETIME",
    }
    with engine.begin() as conn:
        rows = conn.execute(text("PRAGMA table_info(leads)")).fetchall()
        existing_cols = {row[1] for row in rows}
        for col_name, col_def in expected_lead_columns.items():
            if col_name not in existing_cols:
                conn.execute(text(f"ALTER TABLE leads ADD COLUMN {col_name} {col_def}"))


def init_db() -> None:
    """Import all ORM models, create missing tables, and preserve existing data."""
    from backend.app.models import email_attempt, lead  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_schema_compatibility()


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request, rolling back on errors and closing safely."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
