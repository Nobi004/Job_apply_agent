"""Staff session helpers — separate audience from customer JWTs."""

from __future__ import annotations

import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

from ..models.admin import AdminSession

AUDIENCE = "admin"
ABSOLUTE_HOURS = 8
IDLE_MINUTES = 15


def _secret() -> str:
    s = os.environ.get("JWT_SECRET_KEY", "")
    if not s:
        raise RuntimeError("JWT_SECRET_KEY required")
    return s


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def mint_session(db, principal_id: int, ip: str = "") -> str:
    raw = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    db.add(
        AdminSession(
            principal_id=principal_id,
            token_hash=_hash(raw),
            expires_at=now + timedelta(hours=ABSOLUTE_HOURS),
            ip_address=ip,
        )
    )
    db.commit()
    payload = {
        "sub": f"staff:{principal_id}",
        "aud": AUDIENCE,
        "jti": _hash(raw)[:16],
        "sid": _hash(raw),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=ABSOLUTE_HOURS)).timestamp()),
    }
    return str(jwt.encode(payload, _secret(), algorithm="HS256"))


def verify_session_token(db, token: str):
    try:
        payload = jwt.decode(token, _secret(), algorithms=["HS256"], audience=AUDIENCE)
    except JWTError:
        return None
    sid = payload.get("sid")
    if not sid:
        return None
    row = db.query(AdminSession).filter(AdminSession.token_hash == sid).first()
    if not row or row.revoked_at is not None:
        return None
    now = datetime.now(timezone.utc)
    exp = row.expires_at
    if exp is not None:
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now:
            return None
    last = row.last_seen_at or row.created_at
    if last is not None:
        if getattr(last, "tzinfo", None) is None:
            last = last.replace(tzinfo=timezone.utc)
        if (now - last).total_seconds() > IDLE_MINUTES * 60:
            row.revoked_at = now
            try:
                db.commit()
            except Exception:
                pass
            return None
    row.last_seen_at = now
    try:
        db.commit()
    except Exception:
        pass
    return row


def revoke_session(db, token: str) -> bool:
    row = verify_session_token(db, token)
    if not row:
        return False
    row.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return True
