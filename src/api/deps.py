"""FastAPI application and dependency injection."""

from __future__ import annotations

from typing import Generator

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from ..auth import decode_access_token
from ..db import create_session
from ..logging_config import set_log_context


def get_db() -> Generator[Session, None, None]:
    """Get database session dependency."""
    session = create_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_current_user_id(authorization: str = Header(None)) -> int:
    """Extract user ID from JWT token. Raises 401 if invalid."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")

    token = authorization.replace("Bearer ", "")
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    uid = int(user_id)
    set_log_context(user_id=uid)

    try:
        import sentry_sdk

        sentry_sdk.set_user({"id": uid})
    except Exception:
        pass

    return uid


def get_current_user(
    authorization: str = Header(None),
    db: Session = Depends(get_db),
):
    """Extract current user from JWT token. Raises 401 if invalid."""
    from ..models.user import User

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")

    token = authorization.replace("Bearer ", "")
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    uid = int(user_id)
    set_log_context(user_id=uid)

    try:
        import sentry_sdk

        sentry_sdk.set_user({"id": uid})
    except Exception:
        pass

    user = db.query(User).filter(User.id == uid).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def require_admin(
    current_user=Depends(get_current_user),
):
    """Require admin role. Raises 403 if not admin."""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


def get_current_candidate_id(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> int:
    """Get the candidate profile ID for the current user."""
    from ..models.candidate import CandidateProfile

    profile = db.query(CandidateProfile).filter_by(user_id=user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Candidate profile not found. Please complete registration.")
    return profile.id  # type: ignore[return-value]
