"""FastAPI application and dependency injection."""

from __future__ import annotations

import os
from datetime import timezone
from typing import Generator
from urllib.parse import urlparse

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from ..auth import decode_access_token
from ..db import create_session
from ..logging_config import set_log_context

MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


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


def _allowed_origin_hosts() -> set[str]:
    """Host allowlist for cookie-authenticated mutations (CSRF defense)."""
    hosts = set()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","):
        origin = origin.strip()
        if origin:
            hosts.add(urlparse(origin).netloc.lower())
    return hosts


def _resolve_token(authorization: str | None, request: Request | None) -> tuple[str | None, bool]:
    """Return (token, via_cookie). Bearer header wins; else careeros_at cookie."""
    if authorization and authorization.startswith("Bearer "):
        return authorization.replace("Bearer ", ""), False
    if request is not None:
        token = request.cookies.get("careeros_at")
        if token:
            return token, True
    return None, False


def _assert_same_origin(request: Request) -> None:
    """Reject cross-origin cookie-authenticated requests.

    Requests without Origin/Referer (curl, mobile, server-to-server) pass;
    browsers always send Origin on cross-site mutations.
    """
    origin = request.headers.get("origin") or request.headers.get("referer")
    if not origin:
        return
    if urlparse(origin).netloc.lower() not in _allowed_origin_hosts():
        raise HTTPException(status_code=403, detail="Cross-origin request forbidden")


def _check_token_freshness(payload: dict, user) -> None:
    """Reject tokens issued before the user's last password change."""
    changed = user.password_changed_at
    if changed is None:
        return
    if changed.tzinfo is None:
        changed = changed.replace(tzinfo=timezone.utc)
    iat = payload.get("iat")
    # Second granularity on both sides: a token minted in the same second
    # as the change is concurrent, not prior. Anything older is stale.
    if iat is None or int(float(iat)) < int(changed.timestamp()):
        raise HTTPException(status_code=401, detail="Invalid or expired token")


def _load_user(db: Session, user_id: int):
    """Load active user or raise 401 (shared by both auth dependencies)."""
    from ..models.user import User

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def get_current_user_id(
    authorization: str = Header(None),
    request: Request = None,  # type: ignore[assignment]
    db: Session = Depends(get_db),
) -> int:
    """Extract user ID from JWT token. Raises 401 if invalid."""
    token, via_cookie = _resolve_token(authorization, request)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if via_cookie and request is not None and request.method in MUTATING_METHODS:
        _assert_same_origin(request)

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if payload.get("purpose", "access") != "access":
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

    _check_token_freshness(payload, _load_user(db, uid))
    return uid


def get_current_user(
    authorization: str = Header(None),
    request: Request = None,  # type: ignore[assignment]
    db: Session = Depends(get_db),
):
    """Extract current user from JWT token. Raises 401 if invalid."""
    token, via_cookie = _resolve_token(authorization, request)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if via_cookie and request is not None and request.method in MUTATING_METHODS:
        _assert_same_origin(request)

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    if payload.get("purpose", "access") != "access":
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

    user = _load_user(db, uid)
    _check_token_freshness(payload, user)
    return user


def require_admin(
    current_user=Depends(get_current_user),
):
    """Require admin role. Raises 403 if not admin."""
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


def require_verified(
    current_user=Depends(get_current_user),
):
    """Require a verified email. Raises 403 with resend hint if unverified."""
    if not current_user.email_verified_at:
        raise HTTPException(
            status_code=403,
            detail={"message": "Email not verified", "resend": True},
        )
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
