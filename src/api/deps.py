"""FastAPI application and dependency injection."""
from __future__ import annotations

from typing import Generator

from fastapi import Depends
from sqlalchemy.orm import Session

from ..db import create_session, init_models


def get_db() -> Generator[Session, None, None]:
    """Get database session dependency."""
    init_models()
    session = create_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
