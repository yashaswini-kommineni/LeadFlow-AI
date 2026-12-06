"""SQLAlchemy database engine, session management, and initialization."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.core.config import settings


def _build_engine():
    """Create the SQLAlchemy engine using the configured DATABASE_URL."""
    connect_args = {}
    if settings.database_url.startswith("sqlite"):
        # Required for SQLite when used across FastAPI request threads.
        connect_args = {"check_same_thread": False}
    return create_engine(settings.database_url, connect_args=connect_args)


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Modern SQLAlchemy 2.0 declarative base for ORM models."""


def init_db() -> None:
    """Import all ORM models and create missing database tables."""
    from backend.app.models import lead  # noqa: F401

    Base.metadata.create_all(bind=engine)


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
