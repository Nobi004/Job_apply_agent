"""OAuth2 authorization server for AI connector (ChatGPT / Claude) access.

Implements the authorization code flow with optional PKCE, scoped per-user
access/refresh tokens stored as hashes in oauth_grants. Designed to be
independent of the request layer so it can be unit-tested directly.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Optional
from urllib.parse import urlparse

if TYPE_CHECKING:
    from ..models.user import User

from sqlalchemy.orm import Session

from ..auth import create_access_token


class OAuthError(Exception):
    """Raised on OAuth protocol failures (invalid client, bad code, etc.)."""

    def __init__(self, error: str, description: str, status_code: int = 400):
        super().__init__(description)
        self.error = error
        self.description = description
        self.status_code = status_code


# ── Token lifetimes ──────────────────────────────────────────────────────
AUTHORIZATION_CODE_LIFETIME = timedelta(minutes=10)
ACCESS_TOKEN_LIFETIME = timedelta(hours=1)
REFRESH_TOKEN_LIFETIME = timedelta(days=30)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _generate_token() -> str:
    return secrets.token_urlsafe(32)


def _now() -> datetime:
    return datetime.utcnow()


def _get_client(db: Session, client_id: str):
    from ..models.oauth import OAuthClient  # type: ignore

    client = (
        db.query(OAuthClient)
        .filter(OAuthClient.name == client_id, OAuthClient.is_active == True)  # noqa: E712
        .first()
    )
    if not client:
        raise OAuthError("invalid_client", f"Unknown client: {client_id}")
    return client


# Keep in sync with the seed in alembic z1y2x3w4v5u6 and ALL_SCOPES in
# src/api/routes/openapi_export.py.
DEFAULT_CONNECTOR_SCOPES = (
    "jobs:read,jobs:write,ats:scan,applications:read,applications:write,"
    "documents:generate,digest:read,digest:write,outreach:write"
)
DEFAULT_CONNECTOR_CLIENTS = {
    "chatgpt": "https://chatgpt.com/a/gpt-actions/oauth/callback",
    "claude": "https://claude.ai/api/mcp/auth/callback",
}


def seed_default_clients(db: Session) -> None:
    """Idempotently insert the chatgpt/claude connector clients.

    SQLite deployments (including the Azure free demo) create tables with
    create_all and never run alembic, so the migration seed alone is not
    enough for them.
    """
    from ..models.oauth import OAuthClient  # type: ignore

    for name, redirect_uri in DEFAULT_CONNECTOR_CLIENTS.items():
        exists = db.query(OAuthClient).filter(OAuthClient.name == name).first()
        if not exists:
            db.add(
                OAuthClient(
                    name=name,
                    redirect_uri=redirect_uri,
                    scopes=DEFAULT_CONNECTOR_SCOPES,
                    is_active=True,
                )
            )
    db.commit()


def _split_scopes(raw: str) -> set[str]:
    """Split a scope string on commas and/or whitespace (OAuth uses spaces)."""
    return {s for s in re.split(r"[,\s]+", (raw or "").strip()) if s}


# ── PKCE (RFC 7636, S256 only) ──────────────────────────────────────────

# A verifier is 43-128 characters from the RFC 7636 unreserved set.
_VERIFIER_RE = re.compile(r"^[A-Za-z0-9\-._~]{43,128}$")
# An S256 challenge is base64url (no padding) of a SHA-256 digest: 43 chars.
_CHALLENGE_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")


def _s256_challenge(code_verifier: str) -> str:
    """BASE64URL-ENCODE(SHA256(ASCII(code_verifier))) without padding (RFC 7636 §4.2)."""
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _verify_pkce_params(code_challenge: Optional[str], code_challenge_method: Optional[str]) -> str:
    """Validate the PKCE parameters at authorization time; return the challenge.

    PKCE is mandatory for connector clients and S256 is the only accepted
    method (plain is rejected: it offers no interception protection).
    """
    if not code_challenge:
        raise OAuthError("invalid_request", "code_challenge is required (PKCE)")
    if code_challenge_method != "S256":
        raise OAuthError(
            "invalid_request",
            "code_challenge_method must be S256",
        )
    if not _CHALLENGE_RE.match(code_challenge):
        raise OAuthError(
            "invalid_request",
            "code_challenge is malformed for S256 (expected 43 base64url characters)",
        )
    return code_challenge


def _verify_scope(client_scopes: str, requested: str) -> str:
    """Return the intersection of client and requested scopes.

    Accepts both comma- and space-delimited scope strings (RFC 6749 uses
    spaces). An empty/missing request grants all of the client's scopes.
    """
    client_set = _split_scopes(client_scopes)
    requested_set = _split_scopes(requested)
    granted = sorted(client_set & requested_set) if requested_set else sorted(client_set)
    if not granted:
        raise OAuthError(
            "invalid_scope",
            "No requested scopes are authorized for this client",
        )
    return ",".join(granted)


def _redirect_uri_allowed(registered: str, requested: str) -> bool:
    """Exact match, or same https origin as the registered redirect URI.

    ChatGPT's callback path contains the GPT id (https://chatgpt.com/aip/<id>/oauth/callback)
    so it cannot be registered up front; Claude likewise versions its path.
    Restricting to the registered origin keeps redirects off-host.
    """
    if not requested:
        return True
    if requested == registered:
        return True
    reg, req = urlparse(registered), urlparse(requested)
    return (
        req.scheme == "https"
        and reg.scheme == "https"
        and req.netloc.lower() == reg.netloc.lower()
    )


def _store_grant(
    db: Session,
    *,
    user_id: int,
    client_id: int,
    code: Optional[str] = None,
    access_token: Optional[str] = None,
    refresh_token: Optional[str] = None,
    scopes: str,
    expires_in: timedelta,
) -> None:
    from ..models.oauth import OAuthGrant  # type: ignore

    grant = OAuthGrant(
        user_id=user_id,
        client_id=client_id,
        token_hash=_hash_token(code or access_token or refresh_token or ""),
        scopes=scopes,
        expires_at=_now() + expires_in,
        created_at=_now(),
    )
    db.add(grant)
    db.flush()


def authorize(
    db: Session,
    *,
    client_id: str,
    redirect_uri: str,
    scope: str,
    state: str,
    user: User,
    code_challenge: Optional[str] = None,
    code_challenge_method: Optional[str] = None,
) -> dict:
    """Issue an authorization code (or PKCE challenge) for the user.

    Returns a dict with `code`, `state`, and `expires_in`.
    """

    client = _get_client(db, client_id)

    if not _redirect_uri_allowed(client.redirect_uri, redirect_uri or ""):
        raise OAuthError(
            "invalid_request",
            "redirect_uri does not match registered client redirect_uri",
        )

    granted_scopes = _verify_scope(client.scopes, scope)

    # PKCE (S256) is mandatory: reject authorizations that do not carry a
    # well-formed challenge, and bind it to the single-use code below.
    pkce_challenge = _verify_pkce_params(code_challenge, code_challenge_method)

    code = _generate_token()
    code_hash = _hash_token(code)

    from ..models.oauth import OAuthGrant  # type: ignore

    grant = OAuthGrant(
        user_id=user.id,
        client_id=client.id,
        token_hash=code_hash,
        scopes=granted_scopes,
        code_challenge=pkce_challenge,
        code_challenge_method="S256",
        expires_at=_now() + AUTHORIZATION_CODE_LIFETIME,
        created_at=_now(),
    )
    db.add(grant)
    db.flush()

    return {
        "code": code,
        "state": state,
        "expires_in": int(AUTHORIZATION_CODE_LIFETIME.total_seconds()),
        "scopes": granted_scopes,
    }


def exchange(db: Session, *, code: str, code_verifier: Optional[str] = None) -> dict:
    """Exchange an authorization code for access + refresh tokens.

    PKCE (RFC 7636, S256) is mandatory: the code must carry a stored
    challenge and the presented verifier must match it in a constant-time
    comparison. Codes are single-use — consumed on successful exchange AND
    burned on failed PKCE verification so an intercepted code cannot be
    brute-forced. No tokens are issued on any failure path.
    """
    if not code_verifier:
        raise OAuthError(
            "invalid_request",
            "code_verifier is required (PKCE); complete /integrations/authorize with code_challenge first",
        )
    if not _VERIFIER_RE.match(code_verifier):
        raise OAuthError(
            "invalid_request",
            "code_verifier is malformed (RFC 7636: 43-128 unreserved characters)",
        )

    from ..models.oauth import OAuthGrant  # type: ignore

    code_hash = _hash_token(code)
    grant = db.query(OAuthGrant).filter(OAuthGrant.token_hash == code_hash, OAuthGrant.revoked_at.is_(None)).first()
    if not grant or grant.expires_at < _now():
        raise OAuthError("invalid_grant", "Authorization code is invalid or expired")

    if not grant.code_challenge:
        # Codes issued without PKCE are never accepted: revoke and refuse.
        grant.revoked_at = _now()
        db.commit()
        raise OAuthError("invalid_grant", "Authorization code was not issued with PKCE")

    if not hmac.compare_digest(grant.code_challenge, _s256_challenge(code_verifier)):
        # Burn the code so an intercepted code cannot be brute-forced.
        grant.revoked_at = _now()
        db.commit()
        raise OAuthError("invalid_grant", "PKCE verification failed")

    # Consume the code immediately (single-use).
    grant.revoked_at = _now()
    db.flush()

    return _issue_tokens(db, grant.user_id, grant.client_id, grant.scopes)


def exchange_pkce(db: Session, *, code: str, code_verifier: str) -> dict:
    """Exchange an authorization code with mandatory PKCE (S256) verification."""
    return exchange(db, code=code, code_verifier=code_verifier)


def _issue_tokens(db: Session, user_id: int, client_id: int, scopes: str) -> dict:
    access_token = _generate_token()
    refresh_token = _generate_token()

    from ..models.oauth import OAuthGrant  # type: ignore

    grant = OAuthGrant(
        user_id=user_id,
        client_id=client_id,
        token_hash=_hash_token(access_token),
        scopes=scopes,
        expires_at=_now() + ACCESS_TOKEN_LIFETIME,
        created_at=_now(),
    )
    db.add(grant)
    db.flush()

    # Store the refresh token under a second grant row keyed by its hash.
    refresh_grant = OAuthGrant(
        user_id=user_id,
        client_id=client_id,
        token_hash=_hash_token(refresh_token),
        scopes=scopes,
        expires_at=_now() + REFRESH_TOKEN_LIFETIME,
        created_at=_now(),
    )
    db.add(refresh_grant)
    db.commit()

    # Also issue a JWT access token so the API layer can decode `sub`/`scopes`
    # without a DB round-trip on every request (defense in depth).
    jwt_access_token = create_access_token({"sub": str(user_id), "scopes": scopes, "client": str(client_id)})

    return {
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": int(ACCESS_TOKEN_LIFETIME.total_seconds()),
        "refresh_token": refresh_token,
        "scope": scopes,
        # JWT is returned as a convenience for callers that want stateless
        # validation; the DB-backed access_token above is the source of truth.
        "jwt_access_token": jwt_access_token,
    }


def refresh(db: Session, *, refresh_token: str) -> dict:
    """Rotate a refresh token: invalidate old, issue new access + refresh."""
    from ..models.oauth import OAuthGrant  # type: ignore

    refresh_hash = _hash_token(refresh_token)
    grant = db.query(OAuthGrant).filter(OAuthGrant.token_hash == refresh_hash, OAuthGrant.revoked_at.is_(None)).first()
    if not grant or grant.expires_at < _now():
        raise OAuthError("invalid_grant", "Refresh token is invalid or expired")

    grant.revoked_at = _now()
    db.flush()

    return _issue_tokens(db, grant.user_id, grant.client_id, grant.scopes)


def revoke(db: Session, *, token: str) -> None:
    """Revoke a single access or refresh token."""
    from ..models.oauth import OAuthGrant  # type: ignore

    token_hash = _hash_token(token)
    grant = db.query(OAuthGrant).filter(OAuthGrant.token_hash == token_hash).first()
    if grant:
        grant.revoked_at = _now()
        db.commit()


def revoke_user_grants(db: Session, *, user_id: int, client_id: str) -> int:
    """Revoke all grants for a user on a given client (disconnect)."""
    from ..models.oauth import OAuthGrant  # type: ignore

    client = _get_client(db, client_id)
    rows = (
        db.query(OAuthGrant)
        .filter(
            OAuthGrant.user_id == user_id,
            OAuthGrant.client_id == client.id,
            OAuthGrant.revoked_at.is_(None),
        )
        .all()
    )
    for grant in rows:
        grant.revoked_at = _now()
    db.commit()
    return len(rows)


def validate_token(db: Session, *, token: str) -> dict:
    """Validate an access token and return {user_id, scopes, client_id}."""
    from ..models.oauth import OAuthGrant  # type: ignore

    token_hash = _hash_token(token)
    grant = db.query(OAuthGrant).filter(OAuthGrant.token_hash == token_hash, OAuthGrant.revoked_at.is_(None)).first()
    if not grant or grant.expires_at < _now():
        raise OAuthError("invalid_token", "Access token is invalid or expired", status_code=401)

    return {
        "user_id": grant.user_id,
        "client_id": grant.client_id,
        "scopes": grant.scopes,
    }


def has_scope(db: Session, *, user_id: int, client_id: str, scope: str) -> bool:
    """True if the user has an active, non-revoked grant granting `scope`."""
    from ..models.oauth import OAuthGrant  # type: ignore

    client = _get_client(db, client_id)
    grant = (
        db.query(OAuthGrant)
        .filter(
            OAuthGrant.user_id == user_id,
            OAuthGrant.client_id == client.id,
            OAuthGrant.revoked_at.is_(None),
            OAuthGrant.expires_at > _now(),
        )
        .first()
    )
    if not grant:
        return False
    return scope in {s for s in grant.scopes.split(",") if s}
