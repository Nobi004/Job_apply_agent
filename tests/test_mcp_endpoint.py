"""Tests for the MCP streamable HTTP endpoint (/integrations/mcp) for Claude.

Covers Bearer auth on every RPC method, tools/list scope filtering,
tools/call scope enforcement with command logging, and the unauthenticated
GET discovery endpoint.
"""

import hashlib
import os
from datetime import datetime, timedelta, timezone

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")
os.environ.setdefault("ENVIRONMENT", "test")

from src.db import create_session  # noqa: E402
from src.models.integration_command_log import IntegrationCommandLog  # noqa: E402
from src.models.oauth import OAuthClient, OAuthGrant  # noqa: E402

ALL_SCOPES = (
    "jobs:read,jobs:write,ats:scan,applications:read,applications:write,"
    "documents:generate,digest:read,digest:write,outreach:write"
)


def _seed_grant(db, user_id: int, scopes: str, token_value: str) -> None:
    client = db.query(OAuthClient).filter(OAuthClient.name == "claude").first()
    if not client:
        client = OAuthClient(
            name="claude",
            redirect_uri="https://claude.ai/api/mcp/auth/callback",
            scopes=ALL_SCOPES,
            is_active=True,
        )
        db.add(client)
        db.commit()
    db.add(
        OAuthGrant(
            user_id=user_id,
            client_id=client.id,
            token_hash=hashlib.sha256(token_value.encode("utf-8")).hexdigest(),
            scopes=scopes,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
    )
    db.commit()


def _rpc(client, token: str | None, method: str, params: dict | None = None, req_id: int = 1):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.post(
        "/integrations/mcp",
        json={"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}},
        headers=headers,
    )


class TestMCPAuth:
    def test_post_without_token_rejected(self, client):
        r = _rpc(client, None, "tools/list")
        assert r.status_code == 200  # JSON-RPC envelope
        body = r.json()
        assert body["error"]["code"] == -32600
        assert "Bearer" in body["error"]["message"]

    def test_initialize_with_valid_token(self, client):
        _seed_grant(db := create_session(), client.user_id, ALL_SCOPES, "mcp-token-init")
        db.close()
        r = _rpc(client, "mcp-token-init", "initialize")
        assert r.status_code == 200, r.text
        result = r.json()["result"]
        assert result["serverInfo"]["name"] == "careeros"
        assert result["protocolVersion"] == "2024-11-05"

    def test_get_discovery_is_public(self, unauth_client):
        r = unauth_client.get("/integrations/mcp")
        assert r.status_code == 200
        assert r.json()["result"]["serverInfo"]["name"] == "careeros"


class TestMCPScopes:
    def test_tools_list_filters_by_granted_scopes(self, client):
        _seed_grant(db := create_session(), client.user_id, "ats:scan", "mcp-token-list")
        db.close()
        r = _rpc(client, "mcp-token-list", "tools/list")
        tools = {t["name"] for t in r.json()["result"]["tools"]}
        assert tools == {"scan_resume", "scan_library_resume"}

    def test_tools_call_out_of_scope_rejected(self, client):
        _seed_grant(db := create_session(), client.user_id, "ats:scan", "mcp-token-scope")
        db.close()
        r = _rpc(
            client,
            "mcp-token-scope",
            "tools/call",
            {"name": "search_jobs", "arguments": {"query": "python"}},
        )
        assert r.json()["error"]["message"].startswith("Insufficient scope")

    def test_tools_call_executes_and_logs(self, client):
        _seed_grant(db := create_session(), client.user_id, ALL_SCOPES, "mcp-token-call")
        db.close()
        r = _rpc(
            client,
            "mcp-token-call",
            "tools/call",
            {"name": "scan_resume", "arguments": {"resume_text": "John Doe, Python developer"}},
        )
        assert r.status_code == 200, r.text
        assert "content" in r.json()["result"]

        db = create_session()
        logs = db.query(IntegrationCommandLog).all()
        db.close()
        assert len(logs) == 1
        assert logs[0].client == "claude"
        assert logs[0].tool_name == "scan_resume"
        assert logs[0].status == "success"

    def test_tools_call_unknown_tool(self, client):
        _seed_grant(db := create_session(), client.user_id, ALL_SCOPES, "mcp-token-unknown")
        db.close()
        r = _rpc(client, "mcp-token-unknown", "tools/call", {"name": "nope", "arguments": {}})
        assert r.json()["error"]["code"] == -32601
