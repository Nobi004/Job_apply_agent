"""PKCE (RFC 7636, S256) enforcement tests for the connector OAuth flow.

Covers: successful S256 round-trip, challenge persistence, missing challenge,
unsupported/missing method, malformed challenge, missing/incorrect/malformed
verifier, expired codes, code reuse, code burning on failed verification, and
that failed verification never issues tokens.
"""

import base64
import hashlib
import os
from datetime import datetime, timedelta, timezone

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")
os.environ.setdefault("ENVIRONMENT", "test")


from src.db import create_session  # noqa: E402
from src.models.oauth import OAuthClient, OAuthGrant  # noqa: E402
from src.models.user import User  # noqa: E402

ALL_SCOPES = (
    "jobs:read,jobs:write,ats:scan,applications:read,applications:write,"
    "documents:generate,digest:read,digest:write,outreach:write"
)

VERIFIER = "pkce-verifier-" + "x" * 36  # 50 chars, RFC 7636 compliant
WRONG_VERIFIER = "pkce-verifier-" + "y" * 36
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=").decode()


def _seed_client(db):
    client = db.query(OAuthClient).filter(OAuthClient.name == "chatgpt").first()
    if not client:
        client = OAuthClient(
            name="chatgpt",
            redirect_uri="https://chatgpt.com/a/gpt-actions/oauth/callback",
            scopes=ALL_SCOPES,
            is_active=True,
        )
        db.add(client)
        db.commit()
    return client


def _authorize(client, **params):
    base = {
        "client_id": "chatgpt",
        "code_challenge": CHALLENGE,
        "code_challenge_method": "S256",
        "scope": "ats:scan",
    }
    base.update(params)
    return client.get(
        "/integrations/authorize",
        params=base,
        headers={"Authorization": f"Bearer {client.user_token}"},
        follow_redirects=False,
    )


def _exchange(client, **data):
    base = {"grant_type": "authorization_code"}
    base.update(data)
    return client.post("/integrations/token", data=base)


def _grant_count(db):
    return db.query(OAuthGrant).count()


class TestPKCESuccess:
    def test_s256_round_trip_issues_tokens_and_persists_challenge(self, client):
        db = create_session()
        _seed_client(db)
        db.close()

        r = _authorize(client)
        assert r.status_code == 200, r.text
        code = r.json()["code"]

        # The S256 challenge is persisted against the authorization code.
        db = create_session()
        grants = db.query(OAuthGrant).filter(OAuthGrant.code_challenge == CHALLENGE).all()
        db.close()
        assert len(grants) == 1
        assert grants[0].code_challenge_method == "S256"
        assert grants[0].revoked_at is None

        r = _exchange(client, code=code, code_verifier=VERIFIER)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["access_token"]
        assert body["refresh_token"]
        assert body["token_type"] == "Bearer"
        assert "ats:scan" in body["scope"]

    def test_authorization_code_is_single_use(self, client):
        db = create_session()
        _seed_client(db)
        db.close()

        r = _authorize(client)
        code = r.json()["code"]
        assert _exchange(client, code=code, code_verifier=VERIFIER).status_code == 200

        # Reuse (even with the correct verifier) must fail.
        r = _exchange(client, code=code, code_verifier=VERIFIER)
        assert r.status_code == 400
        assert r.json()["detail"]["error"] == "invalid_grant"

    def test_refresh_flow_still_works_after_pkce_exchange(self, client):
        db = create_session()
        _seed_client(db)
        db.close()

        r = _authorize(client)
        refresh = _exchange(client, code=r.json()["code"], code_verifier=VERIFIER).json()["refresh_token"]
        r = client.post("/integrations/token", data={"grant_type": "refresh_token", "refresh_token": refresh})
        assert r.status_code == 200, r.text
        assert r.json()["access_token"]


class TestAuthorizePKCERejections:
    def test_missing_code_challenge_rejected(self, client):
        db = create_session()
        _seed_client(db)
        db.close()

        r = _authorize(client, code_challenge=None, code_challenge_method=None)
        # httpx omits None params, so this exercises a truly absent challenge.
        assert r.status_code == 400
        assert r.json()["detail"]["error"] == "invalid_request"
        assert "code_challenge" in r.json()["detail"]["description"]

    def test_unsupported_challenge_method_plain_rejected(self, client):
        db = create_session()
        _seed_client(db)
        db.close()

        r = _authorize(client, code_challenge_method="plain")
        assert r.status_code == 400
        assert "S256" in r.json()["detail"]["description"]

    def test_missing_challenge_method_rejected(self, client):
        db = create_session()
        _seed_client(db)
        db.close()

        r = _authorize(client, code_challenge_method=None)
        assert r.status_code == 400
        assert "S256" in r.json()["detail"]["description"]

    def test_malformed_challenge_rejected(self, client):
        db = create_session()
        _seed_client(db)
        db.close()

        r = _authorize(client, code_challenge="not-43-chars!")
        assert r.status_code == 400
        assert "malformed" in r.json()["detail"]["description"]


class TestExchangePKCERejections:
    def test_missing_code_verifier_rejected(self, client):
        db = create_session()
        _seed_client(db)
        db.close()

        r = _authorize(client)
        code = r.json()["code"]

        r = _exchange(client, code=code)  # no code_verifier
        assert r.status_code == 400
        assert r.json()["detail"]["error"] == "invalid_request"
        assert "code_verifier" in r.json()["detail"]["description"]

    def test_incorrect_code_verifier_rejected(self, client):
        db = create_session()
        _seed_client(db)
        db.close()

        r = _authorize(client)
        code = r.json()["code"]

        r = _exchange(client, code=code, code_verifier=WRONG_VERIFIER)
        assert r.status_code == 400
        assert r.json()["detail"]["error"] == "invalid_grant"
        assert "PKCE" in r.json()["detail"]["description"]

    def test_malformed_code_verifier_rejected(self, client):
        db = create_session()
        _seed_client(db)
        db.close()

        r = _authorize(client)
        code = r.json()["code"]

        r = _exchange(client, code=code, code_verifier="short")  # < 43 chars
        assert r.status_code == 400
        assert r.json()["detail"]["error"] == "invalid_request"
        assert "malformed" in r.json()["detail"]["description"]

    def test_failed_pkce_burns_code_and_issues_no_tokens(self, client):
        """A wrong verifier must consume the code and create no grants."""
        db = create_session()
        _seed_client(db)
        before = _grant_count(db)
        db.close()

        r = _authorize(client)
        code = r.json()["code"]

        r = _exchange(client, code=code, code_verifier=WRONG_VERIFIER)
        assert r.status_code == 400

        # No access/refresh grants were created by the failed exchange.
        db = create_session()
        assert _grant_count(db) == before + 1  # only the (now revoked) code row
        code_row = db.query(OAuthGrant).filter(OAuthGrant.code_challenge == CHALLENGE).first()
        assert code_row.revoked_at is not None  # burned
        db.close()

        # Even the correct verifier can no longer redeem the burned code.
        r = _exchange(client, code=code, code_verifier=VERIFIER)
        assert r.status_code == 400
        assert r.json()["detail"]["error"] == "invalid_grant"

    def test_expired_authorization_code_rejected(self, client):
        db = create_session()
        oauth_client = _seed_client(db)
        user = db.query(User).filter(User.id == client.user_id).first()
        code = "expired-code-012345678901234567890123456789012"
        db.add(
            OAuthGrant(
                user_id=user.id,
                client_id=oauth_client.id,
                token_hash=hashlib.sha256(code.encode()).hexdigest(),
                scopes="ats:scan",
                code_challenge=CHALLENGE,
                code_challenge_method="S256",
                expires_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1),
                created_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )
        db.commit()
        db.close()

        r = _exchange(client, code=code, code_verifier=VERIFIER)
        assert r.status_code == 400
        assert r.json()["detail"]["error"] == "invalid_grant"

    def test_code_issued_without_pkce_never_accepted(self, client):
        """No fallback: a legacy code without a stored challenge is refused."""
        db = create_session()
        oauth_client = _seed_client(db)
        user = db.query(User).filter(User.id == client.user_id).first()
        code = "legacy-code-0123456789012345678901234567890123"
        db.add(
            OAuthGrant(
                user_id=user.id,
                client_id=oauth_client.id,
                token_hash=hashlib.sha256(code.encode()).hexdigest(),
                scopes="ats:scan",
                code_challenge=None,
                code_challenge_method=None,
                expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=10),
                created_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )
        db.commit()
        db.close()

        r = _exchange(client, code=code, code_verifier=VERIFIER)
        assert r.status_code == 400
        assert r.json()["detail"]["error"] == "invalid_grant"
        assert "PKCE" in r.json()["detail"]["description"]
