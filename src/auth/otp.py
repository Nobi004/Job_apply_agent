"""Email OTP service — issue/verify one-time codes (hashed at rest)."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from ..models.auth_session import EmailOTP

OTP_TTL_MIN = 10
OTP_MAX_ATTEMPTS = 5
RESEND_COOLDOWN_S = 60
OTP_MAX_ISSUES_PER_DAY = 20


class CooldownActive(Exception):
    """A live OTP was issued too recently to resend."""


class TooManyAttempts(Exception):
    """OTP attempt cap exceeded."""


def _pepper() -> str:
    # Dedicated pepper preferred; JWT secret is the documented fallback.
    return os.getenv("OTP_PEPPER", os.environ["JWT_SECRET_KEY"])


def _otp_hash(code: str) -> str:
    return hmac.new(_pepper().encode(), code.encode(), hashlib.sha256).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _live_row(db, user_id: int, purpose: str):
    return (
        db.query(EmailOTP)
        .filter(
            EmailOTP.user_id == user_id,
            EmailOTP.purpose == purpose,
            EmailOTP.consumed_at.is_(None),
            EmailOTP.expires_at > _now(),
        )
        .first()
    )


def issue_otp(db, user_id: int, purpose: str) -> str:
    """Create an OTP, enforcing cooldown + daily cap. Returns plaintext once."""
    if _live_row(db, user_id, purpose) is not None:
        existing = _live_row(db, user_id, purpose)
        assert existing is not None
        created = existing.created_at
        if created is not None:
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            if (_now() - created).total_seconds() < RESEND_COOLDOWN_S:
                raise CooldownActive("OTP sent too recently")
    day_ago = _now() - timedelta(hours=24)
    issued = (
        db.query(EmailOTP)
        .filter(
            EmailOTP.user_id == user_id,
            EmailOTP.purpose == purpose,
            EmailOTP.created_at >= day_ago,
        )
        .count()
    )
    if issued >= OTP_MAX_ISSUES_PER_DAY:
        raise CooldownActive("Daily OTP limit reached. Try again tomorrow.")
    # Latest-code-wins: retire prior live codes for this purpose so verify()
    # can never match a stale row while a newer code is outstanding.
    for old in (
        db.query(EmailOTP)
        .filter(
            EmailOTP.user_id == user_id,
            EmailOTP.purpose == purpose,
            EmailOTP.consumed_at.is_(None),
            EmailOTP.expires_at > _now(),
        )
        .all()
    ):
        old.consumed_at = _now()
    db.flush()
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(
        EmailOTP(
            user_id=user_id,
            purpose=purpose,
            otp_hash=_otp_hash(code),
            expires_at=_now() + timedelta(minutes=OTP_TTL_MIN),
        )
    )
    db.commit()
    return code


def verify_otp(db, user_id: int, purpose: str, code: str) -> bool:
    """Verify a code. Single-use; caps attempts; rejects expired codes."""
    row = _live_row(db, user_id, purpose)
    if row is None:
        return False
    if row.attempts >= OTP_MAX_ATTEMPTS:
        raise TooManyAttempts("too many OTP attempts")
    if not hmac.compare_digest(row.otp_hash, _otp_hash(code)):
        row.attempts = row.attempts + 1  # type: ignore[operator]
        db.commit()
        return False
    row.consumed_at = _now()  # type: ignore[assignment]
    db.commit()
    return True
