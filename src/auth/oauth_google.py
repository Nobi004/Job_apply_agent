"""Google OIDC login — authorization-code flow with PKCE (requests + jose)."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlencode

import requests
from jose import JWTError, jwt

from . import create_access_token

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = {"https://accounts.google.com", "accounts.google.com"}
STATE_TTL_MINUTES = 10


@dataclass
class GoogleProfile:
    email: str
    email_verified: bool
    sub: str
    name: str = ""


class OAuthError(Exception):
    """Google OAuth flow failure (bad state, code exchange, or ID token)."""


def _client_id() -> str:
    return os.getenv("GOOGLE_CLIENT_ID", "")


def _client_secret() -> str:
    return os.getenv("GOOGLE_CLIENT_SECRET", "")


def _redirect_uri() -> str:
    return os.getenv("GOOGLE_REDIRECT_URI", "")


def create_state_token(nonce: str | None = None, next_url: str = "/") -> tuple[str, str, str]:
    """Create a signed state JWT binding nonce + PKCE verifier. Returns (state, nonce, verifier)."""
    nonce = nonce or secrets.token_urlsafe(16)
    verifier = secrets.token_urlsafe(48)
    state = create_access_token(
        {"purpose": "oauth_state", "nonce": nonce, "cv": verifier, "next": next_url},
        expires_delta=timedelta(minutes=STATE_TTL_MINUTES),
    )
    return state, nonce, verifier


def build_authorize_url(client_id: str, redirect_uri: str, state: str, nonce: str, code_challenge: str) -> str:
    """Authorization URL for the Google login redirect."""
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "access_type": "online",
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def _code_challenge(verifier: str) -> str:
    import base64
    import hashlib

    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def exchange_code(code: str, redirect_uri: str, code_verifier: str) -> dict:
    """Exchange an authorization code for tokens. Raises OAuthError."""
    try:
        resp = requests.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": _client_id(),
                "client_secret": _client_secret(),
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
                "code_verifier": code_verifier,
            },
            timeout=10,
        )
        resp.raise_for_status()
        payload: dict = resp.json()
    except Exception as e:
        raise OAuthError(f"code exchange failed: {e}")
    if not isinstance(payload, dict) or "id_token" not in payload:
        raise OAuthError("token response has no id_token")
    return payload


def _signing_key(kid: str):
    certs = requests.get(GOOGLE_CERTS_URL, timeout=10).json()
    for key in certs.get("keys", []):
        if key.get("kid") == kid:
            return key
    raise OAuthError("signing key not found")


def verify_id_token(id_token: str, nonce: str, access_token: str | None = None) -> GoogleProfile:
    """Verify signature, aud, iss, expiry, at_hash binding, and nonce. Raises OAuthError."""
    decode_kwargs: dict = {"algorithms": ["RS256"], "audience": _client_id()}
    # Google includes at_hash; jose requires the access token to check it.
    if access_token is not None:
        decode_kwargs["access_token"] = access_token
    try:
        headers = jwt.get_unverified_headers(id_token)
        key = _signing_key(headers.get("kid", ""))
        claims = jwt.decode(id_token, key, **decode_kwargs)
    except JWTError as e:
        raise OAuthError(f"ID token invalid: {e}")
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise OAuthError("unexpected issuer")
    if claims.get("nonce") != nonce:
        raise OAuthError("nonce mismatch")
    email = claims.get("email", "")
    if not email:
        raise OAuthError("ID token has no email")
    return GoogleProfile(
        email=email,
        email_verified=bool(claims.get("email_verified", False)),
        sub=claims.get("sub", ""),
        name=claims.get("name", ""),
    )
