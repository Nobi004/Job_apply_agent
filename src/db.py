"""Database session factory for SQLAlchemy models.

Provides a session factory that works with both SQLite and PostgreSQL,
using the same DATABASE_URL env var as the legacy tracker.database module.

Hardened for production:
- Connection pooling with configurable pool size
- Session lifecycle management
- Connection health checks
- Pool timeout and recycle settings
"""

import logging
import os
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool, StaticPool

from .models.base import Base

logger = logging.getLogger(__name__)


def get_database_url() -> str:
    """Get database URL from environment, default to SQLite."""
    return os.getenv("DATABASE_URL", "sqlite:///data/careeros.db")


_engine = None
_SessionFactory = None


def get_engine():
    """Get or create the SQLAlchemy engine (singleton).

    Production settings:
    - Pool size: 5 (configurable via DB_POOL_SIZE)
    - Max overflow: 10 (configurable via DB_MAX_OVERFLOW)
    - Pool timeout: 30s (configurable via DB_POOL_TIMEOUT)
    - Pool recycle: 3600s (configurable via DB_POOL_RECYCLE)
    - Pre ping: enabled for connection health checks
    """
    global _engine
    if _engine is None:
        url = get_database_url()
        kwargs = {}

        if url.startswith("sqlite"):
            # SQLite: use check_same_thread=False for multi-threaded access
            kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
            kwargs["poolclass"] = StaticPool if ':memory:' in url or url == 'sqlite://' else QueuePool
        else:
            # PostgreSQL/MySQL: use connection pooling
            pool_size = int(os.getenv("DB_POOL_SIZE", "5"))
            max_overflow = int(os.getenv("DB_MAX_OVERFLOW", "10"))
            pool_timeout = int(os.getenv("DB_POOL_TIMEOUT", "30"))
            pool_recycle = int(os.getenv("DB_POOL_RECYCLE", "3600"))

            kwargs["poolclass"] = QueuePool
            kwargs["pool_size"] = pool_size
            kwargs["max_overflow"] = max_overflow
            kwargs["pool_timeout"] = pool_timeout
            kwargs["pool_recycle"] = pool_recycle
            kwargs["pool_pre_ping"] = True

        _engine = create_engine(url, **kwargs)
        if url.startswith("sqlite"):
            # Enforce foreign keys on every connection so SQLite behaves like
            # PostgreSQL (deterministic relational invariants, no pool-state leaks).
            from sqlalchemy import event

            @event.listens_for(_engine, "connect")
            def _sqlite_on_connect(dbapi_conn, _record):
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        logger.info("Database engine created for: %s", url.split("@")[-1] if "@" in url else url)

    return _engine


def get_session_factory():
    """Get or create the session factory (singleton)."""
    global _SessionFactory
    if _SessionFactory is None:
        _SessionFactory = sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _SessionFactory


def create_session() -> Session:
    """Create a new database session."""
    factory = get_session_factory()
    return factory()  # type: ignore[no-any-return]


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """Context manager for database sessions.

    Ensures proper cleanup:
    - Commits on success
    - Rolls back on exception
    - Always closes session
    """
    import logging

    session = create_session()
    try:
        yield session
        session.commit()
    except Exception as e:
        logging.getLogger("careeros.db").warning("DB session rollback: %s", e)
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency for database sessions.

    Yields a session and ensures cleanup after the request.
    """
    import logging

    session = create_session()
    try:
        yield session
        session.commit()
    except Exception as e:
        logging.getLogger("careeros.db").warning("DB session rollback: %s", e)
        session.rollback()
        raise
    finally:
        session.close()


def init_models():
    """Create all tables defined by SQLAlchemy models.

    Call this once at startup. In production, use Alembic migrations instead.
    """
    engine = get_engine()
    Base.metadata.create_all(engine)


def check_db_health() -> dict:
    """Check database connectivity and return health status.

    Returns:
        dict with 'healthy' bool and optional 'error' string
    """
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(__import__("sqlalchemy").text("SELECT 1"))
        return {"healthy": True}
    except Exception as e:
        logger.error("Database health check failed: %s", e)
        return {"healthy": False, "error": str(e)}


def get_db_stats() -> dict:
    """Get database connection pool statistics.

    Returns:
        dict with pool stats for monitoring
    """
    engine = get_engine()
    pool = engine.pool
    return {
        "pool_size": getattr(pool, "size", lambda: "N/A")(),
        "checked_in": getattr(pool, "checkedin", lambda: "N/A")(),
        "checked_out": getattr(pool, "checkedout", lambda: "N/A")(),
        "overflow": getattr(pool, "overflow", lambda: "N/A")(),
    }


def reset_engine():
    """Reset the engine singleton (for testing only)."""
    global _engine, _SessionFactory
    if _engine:
        _engine.dispose()
    _engine = None
    _SessionFactory = None
