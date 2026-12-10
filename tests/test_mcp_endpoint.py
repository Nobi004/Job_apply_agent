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
        assert r.status_code == 401
        assert r.headers["www-authenticate"].startswith('Bearer resource_metadata="')
        assert r.headers["www-authenticate"].endswith("/.well-known/oauth-protected-resource/integrations/mcp\"")
        body = r.json()
        assert body["error"]["code"] == -32600
        assert "Bearer" in body["error"]["message"]

    def test_notifications_get_202_without_body(self, client):
        _seed_grant(db := create_session(), client.user_id, ALL_SCOPES, "mcp-token-notify")
        db.close()
        r = _rpc(client, "mcp-token-notify", "notifications/initialized")
        assert r.status_code == 202

    def test_delete_session_not_supported(self, unauth_client):
        r = unauth_client.delete("/integrations/mcp")
        assert r.status_code == 405

    def test_well_known_protected_resource_metadata(self, unauth_client):
        r = unauth_client.get("/.well-known/oauth-protected-resource/integrations/mcp")
        assert r.status_code == 200
        body = r.json()
        assert body["resource"].endswith("/integrations/mcp")
        assert body["authorization_servers"] == [body["resource"].removesuffix("/integrations/mcp")]
        assert "jobs:read" in body["scopes_supported"]

    def test_well_known_authorization_server_metadata(self, unauth_client):
        r = unauth_client.get("/.well-known/oauth-authorization-server")
        assert r.status_code == 200
        body = r.json()
        assert body["authorization_endpoint"].endswith("/integrations/authorize")
        assert body["token_endpoint"].endswith("/integrations/token")
        assert body["code_challenge_methods_supported"] == ["S256"]
        assert body["token_endpoint_auth_methods_supported"] == ["none"]

    def test_initialize_echoes_supported_protocol_version(self, client):
        _seed_grant(db := create_session(), client.user_id, ALL_SCOPES, "mcp-token-neg-1")
        db.close()
        r = _rpc(client, "mcp-token-neg-1", "initialize", {"protocolVersion": "2025-06-18"})
        assert r.json()["result"]["protocolVersion"] == "2025-06-18"

    def test_initialize_offers_latest_for_unknown_protocol_version(self, client):
        _seed_grant(db := create_session(), client.user_id, ALL_SCOPES, "mcp-token-neg-2")
        db.close()
        r = _rpc(client, "mcp-token-neg-2", "initialize", {"protocolVersion": "1999-01-01"})
        assert r.json()["result"]["protocolVersion"] == "2025-06-18"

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


class TestMCPToolMetadata:
    def test_tools_list_uses_input_schema_and_annotations(self, client):
        _seed_grant(db := create_session(), client.user_id, ALL_SCOPES, "mcp-token-meta")
        db.close()
        tools = {t["name"]: t for t in _rpc(client, "mcp-token-meta", "tools/list").json()["result"]["tools"]}
        assert len(tools) == 11
        for tool in tools.values():
            assert "inputSchema" in tool and "input_schema" not in tool
            assert tool["title"]
            ann = tool["annotations"]
            assert set(ann) >= {"title", "readOnlyHint", "destructiveHint"}
        assert tools["scan_resume"]["annotations"]["readOnlyHint"] is True
        assert tools["search_jobs"]["annotations"]["readOnlyHint"] is False
        assert tools["send_digest"]["annotations"]["destructiveHint"] is True

    def test_tool_failure_is_reported_as_is_error_result(self, client, monkeypatch):
        from src.integrations.tools import TOOL_REGISTRY
        from src.integrations.services import IntegrationServiceError

        def _boom(**_kwargs):
            raise IntegrationServiceError("resume is missing")

        monkeypatch.setattr(TOOL_REGISTRY["scan_resume"], "handler", _boom)
        _seed_grant(db := create_session(), client.user_id, ALL_SCOPES, "mcp-token-iserr")
        db.close()
        r = _rpc(
            client,
            "mcp-token-iserr",
            "tools/call",
            {"name": "scan_resume", "arguments": {"resume_text": "x"}},
        )
        body = r.json()
        assert "error" not in body
        assert body["result"]["isError"] is True
        assert body["result"]["content"][0]["text"] == "resume is missing"

    def test_unexpected_exception_does_not_leak_message(self, client, monkeypatch):
        from src.integrations.tools import TOOL_REGISTRY

        def _boom(**_kwargs):
            raise RuntimeError("secret internal detail")

        monkeypatch.setattr(TOOL_REGISTRY["scan_resume"], "handler", _boom)
        _seed_grant(db := create_session(), client.user_id, ALL_SCOPES, "mcp-token-crash")
        db.close()
        r = _rpc(
            client,
            "mcp-token-crash",
            "tools/call",
            {"name": "scan_resume", "arguments": {"resume_text": "x"}},
        )
        result = r.json()["result"]
        assert result["isError"] is True
        assert "secret internal detail" not in result["content"][0]["text"]
