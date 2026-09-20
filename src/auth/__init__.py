"""Authentication module — JWT + password hashing."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from jose import JWTError, jwt

# Require JWT_SECRET_KEY in environment — no insecure fallback
SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "")
if not SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY environment variable is required. "
        'Generate one with: python -c "import secrets; print(secrets.token_hex(32))"'
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

# In-memory access-token denylist (JTI → exp timestamp). Redis-backed in prod
# via rate-limiter client when available; this fallback prevents post-logout reuse
# within a single worker. Entries are pruned on check.
_revoked_jti: dict[str, float] = {}


def revoke_access_token(jti: str, exp_ts: float) -> None:
    _revoked_jti[jti] = exp_ts


def is_access_token_revoked(jti: str) -> bool:
    import time

    now = time.time()
    # prune expired
    for k in [k for k, v in _revoked_jti.items() if v < now]:
        _revoked_jti.pop(k, None)
    return jti in _revoked_jti


# Legacy PBKDF2 marker — used to detect old hashes for backward compatibility
_PBKDF2_MARKER = "$"


def hash_password(password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode(), salt).decode()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a hash.

    Supports both bcrypt hashes and legacy PBKDF2 hashes (for migration).
    PBKDF2 hashes contain a '$' separator but are NOT valid bcrypt hashes.
    """
    try:
        stored_bytes = hashed_password.encode()

        # Detect legacy PBKDF2 format: hex$hex (no leading '$2')
        if _PBKDF2_MARKER in hashed_password and not hashed_password.startswith("$2"):
            salt, stored_hex = hashed_password.split("$", 1)
            dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode(), salt.encode(), 100000)
            return hmac.compare_digest(dk.hex(), stored_hex)

        # bcrypt format
        return bcrypt.checkpw(plain_password.encode(), stored_bytes)
    except (ValueError, AttributeError):
        return False


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token with unique id, version, and issued-at."""
    now = datetime.now(timezone.utc)
    to_encode = data.copy()
    expire = now + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    to_encode.setdefault("jti", secrets.token_hex(8))
    to_encode.setdefault("ver", 1)
    to_encode.setdefault("iat", int(now.timestamp()))
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)  # type: ignore[no-any-return]


def decode_access_token(token: str) -> Optional[dict]:
    """Decode and validate a JWT token. Returns payload or None."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("ver", 1) != 1:
            return None
        jti = payload.get("jti")
        if jti and is_access_token_revoked(jti):
            return None
        return payload  # type: ignore[no-any-return]
    except JWTError:
        return None
