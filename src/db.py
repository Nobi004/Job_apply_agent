"""Database session factory for SQLAlchemy models.

Provides a session factory that works with both SQLite and PostgreSQL,
using the same DATABASE_URL env var as the legacy tracker.database module.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .models.base import Base


def get_database_url() -> str:
    """Get database URL from environment, default to SQLite."""
    return os.getenv("DATABASE_URL", "sqlite:///data/jobs.db")


_engine = None
_SessionFactory = None


def get_engine():
    """Get or create the SQLAlchemy engine (singleton)."""
    global _engine
    if _engine is None:
        url = get_database_url()
        kwargs = {}
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        _engine = create_engine(url, **kwargs)
    return _engine


def get_session_factory():
    """Get or create the session factory (singleton)."""
    global _SessionFactory
    if _SessionFactory is None:
        _SessionFactory = sessionmaker(bind=get_engine())
    return _SessionFactory


def create_session():
    """Create a new database session."""
    factory = get_session_factory()
    return factory()


def init_models():
    """Create all tables defined by SQLAlchemy models.

    Call this once at startup. In production, use Alembic migrations instead.
    """
    engine = get_engine()
    Base.metadata.create_all(engine)
