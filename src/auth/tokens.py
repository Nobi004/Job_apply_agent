"""Session token service — access JWTs plus rotating opaque refresh tokens."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from ..models.auth_session import RefreshToken
from ..models.user import AuditLog
from . import SECRET_KEY, create_access_token

REFRESH_DAYS = 7
REMEMBER_DAYS = 30


class ReuseDetected(Exception):
    """A rotated (consumed) refresh token was presented again."""


class InvalidToken(Exception):
    """Refresh token unknown, expired, or revoked without rotation."""


@dataclass
class TokenPair:
    access_token: str
    refresh_token: str
    refresh_expires_at: datetime


def _hash(raw: str) -> str:
    return hmac.new(SECRET_KEY.encode(), raw.encode(), hashlib.sha256).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_token_pair(db, user_id: int, ip: str, user_agent: str, remember: bool = False) -> TokenPair:
    """Issue a fresh access + refresh pair and persist the refresh row."""
    access = create_access_token({"sub": str(user_id)})
    raw = secrets.token_hex(32)
    expires_at = _now() + timedelta(days=REMEMBER_DAYS if remember else REFRESH_DAYS)
    db.add(
        RefreshToken(
            user_id=user_id,
            token_hash=_hash(raw),
            expires_at=expires_at,
            ip=ip,
            user_agent=(user_agent or "")[:500],
        )
    )
    db.commit()
    return TokenPair(access_token=access, refresh_token=raw, refresh_expires_at=expires_at)


def _live_row(db, token_hash: str):
    return (
        db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash, RefreshToken.revoked_at.is_(None)).first()
    )


def _has_successor(db, row: RefreshToken) -> bool:
    count = (
        db.query(RefreshToken).filter(RefreshToken.rotated_from == row.id, RefreshToken.revoked_at.is_(None)).count()
    )
    return int(count) > 0


def revoke_token_family(db, user_id: int) -> int:
    """Revoke every active refresh token for a user. Returns rows revoked."""
    now = _now()
    rows = db.query(RefreshToken).filter(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)).all()
    for row in rows:
        row.revoked_at = now  # type: ignore[assignment]
    db.commit()
    return len(rows)


def revoke_single_token(db, raw_token: str) -> bool:
    row = _live_row(db, _hash(raw_token))
    if not row:
        return False
    row.revoked_at = _now()  # type: ignore[assignment]
    db.commit()
    return True


def rotate_refresh_token(db, raw_token: str, ip: str, user_agent: str) -> TokenPair:
    """Consume a refresh token and return a fresh pair.

    Raises ReuseDetected when a rotated token is replayed (family is
    revoked and audited here; callers should also alert the user).
    Raises InvalidToken for unknown/expired tokens.
    """
    digest = _hash(raw_token)
    row = _live_row(db, digest)
    if row is None:
        consumed = db.query(RefreshToken).filter(RefreshToken.token_hash == digest).first()
        if consumed is not None and _has_successor(db, consumed):
            revoke_token_family(db, consumed.user_id)
            db.add(
                AuditLog(
                    user_id=consumed.user_id,
                    action="auth.refresh_reuse",
                    resource="auth",
                    ip_address=ip,
                )
            )
            db.commit()
            raise ReuseDetected("refresh token reuse detected")
        raise InvalidToken("unknown or expired refresh token")
    if row.expires_at.replace(tzinfo=timezone.utc) < _now():
        raise InvalidToken("refresh token expired")
    row.revoked_at = _now()  # type: ignore[assignment]
    db.flush()
    return _rotate_from(db, row, ip, user_agent)


def _rotate_from(db, old: RefreshToken, ip: str, user_agent: str) -> TokenPair:
    """Create the successor pair linked to a consumed row."""
    remember = (old.expires_at - old.created_at) > timedelta(days=REFRESH_DAYS)  # type: ignore[operator]
    pair = create_token_pair(db, old.user_id, ip, user_agent, remember=remember)  # type: ignore[arg-type]
    new_row = db.query(RefreshToken).filter(RefreshToken.token_hash == _hash(pair.refresh_token)).first()
    new_row.rotated_from = old.id  # type: ignore[assignment]
    db.commit()
    return pair
