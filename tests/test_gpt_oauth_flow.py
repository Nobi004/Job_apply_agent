"""End-to-end tests for connecting ChatGPT (Custom GPT Actions) via OAuth.

Covers the browser authorization-code flow ChatGPT drives: authorize
redirect, login round-trip, form-encoded token exchange, scope handling,
redirect_uri origin rules, and an OAuth-authenticated tool call that lands
in the command log.
"""

import base64
import hashlib
import os
from urllib.parse import parse_qs, urlparse

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")
os.environ.setdefault("ENVIRONMENT", "test")


from src.db import create_session  # noqa: E402
from src.models.integration_command_log import IntegrationCommandLog  # noqa: E402
from src.models.oauth import OAuthClient  # noqa: E402

CHATGPT_REDIRECT = "https://chatgpt.com/aip/g-abc123/oauth/callback"
ALL_SCOPES = (
    "jobs:read,jobs:write,ats:scan,applications:read,applications:write,"
    "documents:generate,digest:read,digest:write,outreach:write"
)

# RFC 7636 PKCE: verifier is 43-128 unreserved chars; challenge is
# base64url(SHA256(verifier)) without padding (43 chars).
PKCE_VERIFIER = "chatgpt-verifier-" + "a" * 36  # 53 chars
PKCE_CHALLENGE = base64.urlsafe_b64encode(
    hashlib.sha256(PKCE_VERIFIER.encode()).digest()
).rstrip(b"=").decode()


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _seed_chatgpt_client(db):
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


def _authorize_json(client, token, **params):
    """Call /integrations/authorize in API mode (no response_type) -> code JSON."""
    base = {
        "client_id": "chatgpt",
        "code_challenge": PKCE_CHALLENGE,
        "code_challenge_method": "S256",
    }
    base.update(params)
    r = client.get(
        "/integrations/authorize",
        params=base,
        headers=auth_header(token),
        follow_redirects=False,
    )
    return r


class TestChatGPTAuthorizeFlow:
    def test_browser_authorize_redirects_with_code_and_state(self, client):
        db = create_session()
        _seed_chatgpt_client(db)
        db.close()

        r = client.get(
            "/integrations/authorize",
            params={
                "response_type": "code",
                "client_id": "chatgpt",
                "redirect_uri": CHATGPT_REDIRECT,
                "scope": "ats:scan jobs:read",
                "state": "chatgpt-state-1",
                "code_challenge": PKCE_CHALLENGE,
                "code_challenge_method": "S256",
            },
            headers=auth_header(client.user_token),
            follow_redirects=False,
        )
        assert r.status_code == 302, r.text
        loc = r.headers["location"]
        assert loc.startswith(CHATGPT_REDIRECT + "?")
        query = parse_qs(urlparse(loc).query)
        assert query["state"] == ["chatgpt-state-1"]
        assert query["code"]  # single-use authorization code issued

    def test_api_authorize_grants_space_delimited_scopes(self, client):
        db = create_session()
        _seed_chatgpt_client(db)
        db.close()

        r = _authorize_json(
            client, client.user_token, scope="ats:scan jobs:read", state="s1"
        )
        assert r.status_code == 200, r.text
        body = r.json()
        # Stored comma-delimited, RFC 6749 request was space-delimited.
        assert body["scopes"] == "ats:scan,jobs:read"
        assert body["state"] == "s1"
        assert body["code"]

    def test_unauthenticated_browser_redirects_to_login_with_next(self, client):
        db = create_session()
        _seed_chatgpt_client(db)
        db.close()

        # No Authorization header and no cookie: real session resolution.
        r = client.get(
            "/integrations/authorize",
            params={
                "response_type": "code",
                "client_id": "chatgpt",
                "redirect_uri": CHATGPT_REDIRECT,
                "scope": "ats:scan",
                "state": "st",
            },
            follow_redirects=False,
        )
        assert r.status_code == 302, r.text
        loc = r.headers["location"]
        assert "/login?next=" in loc
        # next is a quoted same-site path back into the authorize endpoint.
        assert "%2Fapi%2Fintegrations%2Fauthorize" in loc
        assert "response_type=code" in loc.replace("%3D", "=") or "response_type%3Dcode" in loc

    def test_off_origin_redirect_uri_rejected(self, client):
        db = create_session()
        _seed_chatgpt_client(db)
        db.close()

        r = client.get(
            "/integrations/authorize",
            params={
                "response_type": "code",
                "client_id": "chatgpt",
                "redirect_uri": "https://evil.example.com/steal",
                "scope": "ats:scan",
            },
            headers=auth_header(client.user_token),
            follow_redirects=False,
        )
        assert r.status_code == 400, r.text

    def test_same_origin_alternate_path_allowed(self, client):
        """ChatGPT's per-GPT callback path cannot be registered up front."""
        db = create_session()
        _seed_chatgpt_client(db)
        db.close()

        r = client.get(
            "/integrations/authorize",
            params={
                "response_type": "code",
                "client_id": "chatgpt",
                "redirect_uri": "https://chatgpt.com/connector/oauth/callback-xyz",
                "scope": "ats:scan",
                "code_challenge": PKCE_CHALLENGE,
                "code_challenge_method": "S256",
            },
            headers=auth_header(client.user_token),
            follow_redirects=False,
        )
        assert r.status_code == 302, r.text
        assert r.headers["location"].startswith("https://chatgpt.com/connector/oauth/callback-xyz?")


class TestChatGPTTokenExchange:
    def test_form_encoded_authorization_code_exchange(self, client):
        db = create_session()
        _seed_chatgpt_client(db)
        db.close()

        r = _authorize_json(client, client.user_token, scope="ats:scan jobs:read")
        assert r.status_code == 200, r.text
        code = r.json()["code"]

        # ChatGPT's OAuth client posts RFC 6749 form-encoded bodies.
        r = client.post(
            "/integrations/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": CHATGPT_REDIRECT,
                "code_verifier": PKCE_VERIFIER,
                "client_id": "chatgpt",
            },
        )
        assert r.status_code == 200, r.text
        token = r.json()
        assert token["access_token"]
        assert token["token_type"] == "Bearer"
        assert token["expires_in"] > 0

    def test_json_token_exchange_still_works(self, client):
        db = create_session()
        _seed_chatgpt_client(db)
        db.close()

        r = _authorize_json(client, client.user_token, scope="ats:scan")
        code = r.json()["code"]
        r = client.post(
            "/integrations/token",
            json={"grant_type": "authorization_code", "code": code, "code_verifier": PKCE_VERIFIER},
        )
        assert r.status_code == 200, r.text
        assert r.json()["access_token"]

    def test_refresh_round_trip(self, client):
        db = create_session()
        _seed_chatgpt_client(db)
        db.close()

        r = _authorize_json(client, client.user_token, scope="ats:scan")
        code = r.json()["code"]
        r = client.post(
            "/integrations/token",
            data={"grant_type": "authorization_code", "code": code, "code_verifier": PKCE_VERIFIER},
        )
        refresh = r.json()["refresh_token"]

        r = client.post(
            "/integrations/token",
            data={"grant_type": "refresh_token", "refresh_token": refresh},
        )
        assert r.status_code == 200, r.text
        assert r.json()["access_token"]


class TestChatGPTToolCall:
    def test_oauth_token_calls_tool_and_is_logged(self, client):
        """Full ChatGPT round-trip: authorize -> token -> tool -> command log."""
        db = create_session()
        _seed_chatgpt_client(db)
        db.close()

        r = _authorize_json(client, client.user_token, scope="ats:scan")
        code = r.json()["code"]
        r = client.post(
            "/integrations/token",
            data={"grant_type": "authorization_code", "code": code, "code_verifier": PKCE_VERIFIER},
        )
        access_token = r.json()["access_token"]

        r = client.post(
            "/integrations/scan_resume",
            json={"resume_text": "John Doe — Python developer with FastAPI experience"},
            headers=auth_header(access_token),
        )
        assert r.status_code == 200, r.text

        db = create_session()
        logs = db.query(IntegrationCommandLog).all()
        db.close()
        assert len(logs) == 1
        assert logs[0].client == "chatgpt"
        assert logs[0].tool_name == "scan_resume"
        assert logs[0].status == "success"

    def test_tool_call_without_required_scope_is_rejected_and_logged(self, client):
        """A grant lacking the tool's scope gets 403, and the attempt is logged."""
        db = create_session()
        _seed_chatgpt_client(db)
        db.close()

        r = _authorize_json(client, client.user_token, scope="jobs:read")
        code = r.json()["code"]
        r = client.post(
            "/integrations/token",
            data={"grant_type": "authorization_code", "code": code, "code_verifier": PKCE_VERIFIER},
        )
        access_token = r.json()["access_token"]

        # search_jobs requires jobs:read? No — it requires the jobs:read scope,
        # but scan_resume needs ats:scan which this grant lacks.
        r = client.post(
            "/integrations/scan_resume",
            json={"resume_text": "John Doe"},
            headers=auth_header(access_token),
        )
        assert r.status_code == 403, r.text
        assert r.json()["detail"]["error"] == "insufficient_scope"

        db = create_session()
        logs = db.query(IntegrationCommandLog).all()
        db.close()
        assert len(logs) == 1
        assert logs[0].status == "error"
        assert "insufficient_scope" in (logs[0].error_message or "")

    def test_bearer_token_missing_returns_401_oauth_error(self, client):
        """OAuthError must surface as 401 {error}, not a 500 via the catch-all."""
        r = client.post(
            "/integrations/scan_resume",
            json={"resume_text": "John Doe"},
        )
        assert r.status_code == 401, r.text
        body = r.json()
        assert body["error"] == "invalid_request"


class TestProductionAuthWiring:
    """Regression: router-level auth must not block ChatGPT's protocol calls.

    The `client` fixture overrides get_current_user, which used to mask the
    integrations router's router-level require_verified dependency. These use
    `unauth_client` (no override) to mirror production.
    """

    def test_token_endpoint_reachable_without_session(self, unauth_client):
        r = unauth_client.post(
            "/integrations/token",
            data={
                "grant_type": "authorization_code",
                "code": "bogus",
                "code_verifier": PKCE_VERIFIER,
            },
        )
        # Must reach the handler (400 invalid_grant), not 401 from router auth.
        assert r.status_code == 400, r.text
        assert r.json()["detail"]["error"] == "invalid_grant"

    def test_authorize_redirects_anonymous_browser_to_login(self, unauth_client):
        r = unauth_client.get(
            "/integrations/authorize",
            params={
                "response_type": "code",
                "client_id": "chatgpt",
                "redirect_uri": "https://chatgpt.com/aip/g-x/oauth/callback",
                "scope": "ats:scan",
            },
            follow_redirects=False,
        )
        assert r.status_code == 302, r.text
        assert "/login?next=" in r.headers["location"]


class TestGPTSchema:
    def test_schema_declares_oauth2_flow(self, client):
        r = client.get("/gpt-schema.json")
        assert r.status_code == 200, r.text
        schema = r.json()

        oauth2 = schema["components"]["securitySchemes"]["oauth2"]
        assert oauth2["type"] == "oauth2"
        flow = oauth2["flows"]["authorizationCode"]
        assert flow["authorizationUrl"].endswith("/api/integrations/authorize")
        assert flow["tokenUrl"].endswith("/integrations/token")
        assert "ats:scan" in flow["scopes"]

        for path, methods in schema["paths"].items():
            for method, op in methods.items():
                assert "oauth2" in op["security"][0], f"{method.upper()} {path}"

    def test_schema_servers_are_https_azure(self, client):
        schema = client.get("/gpt-schema.json").json()
        assert schema["servers"][0]["url"].startswith("https://")
        assert len(schema["paths"]) == 11
