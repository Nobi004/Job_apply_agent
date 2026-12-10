"""MCP (Model Context Protocol) server for Claude connector.

Exposes /integrations/mcp as a streamable HTTP endpoint. Claude clients
connect here to discover and call CareerOS tools via JSON-RPC 2.0.

Auth: clients send their OAuth access token in the Authorization header
(Bearer). The token is validated against oauth_grants on every request.
Unauthenticated requests get HTTP 401 with a WWW-Authenticate header that
points at the protected-resource metadata (RFC 9728), which is how MCP
clients discover the OAuth flow.
"""

from __future__ import annotations

import inspect
import logging
import time as _time
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from .oauth import OAuthError, validate_token
from .services import IntegrationServiceError, log_command
from .tools import TOOL_REGISTRY, get_tool, tools_for_scopes

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/integrations", tags=["integrations"])
# RFC 8414 / RFC 9728 metadata lives at fixed root-level well-known paths.
well_known_router = APIRouter()

# MCP error codes
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

# Protocol versions this server speaks, newest first. Clients that omit the
# version are assumed to speak the original 2024-11-05 revision.
SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
LATEST_PROTOCOL_VERSION = SUPPORTED_PROTOCOL_VERSIONS[0]
LEGACY_PROTOCOL_VERSION = "2024-11-05"


def negotiate_protocol_version(requested: Any) -> str:
    """Echo the client's version when supported, else offer the latest one."""
    if requested is None:
        return LEGACY_PROTOCOL_VERSION
    if requested in SUPPORTED_PROTOCOL_VERSIONS:
        return requested
    return LATEST_PROTOCOL_VERSION


def _make_result(result: Any, req_id: Any) -> dict:
    return {"jsonrpc": "2.0", "result": result, "id": req_id}


def _make_error(code: int, message: str, req_id: Any) -> dict:
    return {"jsonrpc": "2.0", "error": {"code": code, "message": message}, "id": req_id}


def _tool_error_result(message: str) -> dict:
    """Tool execution failures are reported in the result with isError (MCP spec)."""
    return {"content": [{"type": "text", "text": message}], "isError": True}


def _bearer_token(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.startswith("Bearer "):
        return auth[len("Bearer ") :]
    return None


def _public_base(request: Request) -> str:
    """Externally visible origin, honouring reverse-proxy headers (Azure App Service)."""
    scheme = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{scheme.split(',')[0].strip()}://{host.split(',')[0].strip()}"


def _resource_metadata_url(request: Request) -> str:
    return f"{_public_base(request)}/.well-known/oauth-protected-resource/integrations/mcp"


def _authenticate(db, request: Request) -> dict:
    token = _bearer_token(request)
    if not token:
        raise OAuthError("invalid_request", "Missing Bearer token", status_code=401)
    return validate_token(db, token=token)


def _unauthorized(request: Request, req_id: Any, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content=_make_error(INVALID_REQUEST, message, req_id),
        headers={"WWW-Authenticate": f'Bearer resource_metadata="{_resource_metadata_url(request)}"'},
    )


async def _dispatch(request: Request, db, body: dict, token_info: dict) -> dict | None:
    req_id = body.get("id")
    method = body.get("method")
    params = body.get("params") or {}

    user_id = token_info["user_id"]
    granted = {s for s in token_info["scopes"].split(",") if s}

    if method == "initialize":
        return _make_result(
            {
                "protocolVersion": negotiate_protocol_version(params.get("protocolVersion")),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "careeros", "version": "1.0.0"},
            },
            req_id,
        )

    if method == "tools/list":
        tools = tools_for_scopes(token_info["scopes"])
        return _make_result({"tools": tools}, req_id)

    if method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments", {})

        try:
            tool = get_tool(tool_name)
        except KeyError:
            return _make_error(METHOD_NOT_FOUND, f"Unknown tool: {tool_name}", req_id)

        if tool.scope not in granted:
            return _make_error(INVALID_PARAMS, f"Insufficient scope: {tool.scope}", req_id)

        start = _time.time()
        error_message = None
        result_value = None
        status = "success"

        try:
            if inspect.iscoroutinefunction(tool.handler):
                result_value = await tool.handler(db=db, user_id=user_id, **arguments)
            else:
                result_value = tool.handler(db=db, user_id=user_id, **arguments)
            return _make_result(
                {"content": [{"type": "text", "text": str(result_value)}]},
                req_id,
            )
        except IntegrationServiceError as e:
            status = "error"
            error_message = str(e)
            result_value = {"error": str(e)}
            return _make_result(_tool_error_result(str(e)), req_id)
        except Exception as e:
            status = "error"
            error_message = str(e)
            result_value = {"error": "internal error"}
            logger.exception("MCP tool %s failed", tool_name)
            return _make_result(_tool_error_result("The tool failed due to an internal error."), req_id)
        finally:
            duration_ms = int((_time.time() - start) * 1000)
            log_command(
                db,
                user_id=user_id,
                client="claude",
                tool_name=tool_name,
                arguments=arguments,
                result=result_value,
                status=status,
                error_message=error_message,
                duration_ms=duration_ms,
                ip_address=request.client.host if request.client else None,
            )

    return _make_error(METHOD_NOT_FOUND, f"Unknown method: {method}", req_id)


@router.post("/mcp")
async def mcp_endpoint(request: Request):
    """MCP streamable HTTP endpoint for Claude connectors."""
    from src.api.deps import get_db as _get_db

    try:
        body = await request.json()
    except Exception:
        return JSONResponse(content=_make_error(PARSE_ERROR, "Parse error", None))
    if not isinstance(body, dict):
        return JSONResponse(content=_make_error(INVALID_REQUEST, "Invalid request", None))

    req_id = body.get("id")
    method = body.get("method") or ""

    db = next(_get_db())
    try:
        try:
            token_info = _authenticate(db, request)
        except OAuthError as e:
            return _unauthorized(request, req_id, e.description)

        # Client notifications (e.g. notifications/initialized) carry no id and get no body.
        if method.startswith("notifications/"):
            return Response(status_code=202)

        result = await _dispatch(request, db, body, token_info)
        return JSONResponse(content=result)
    finally:
        db.close()


@router.get("/mcp")
async def mcp_discover():
    """MCP discovery endpoint."""
    return JSONResponse(
        content={
            "jsonrpc": "2.0",
            "result": {
                "protocolVersion": LATEST_PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "careeros", "version": "1.0.0"},
            },
            "id": None,
        }
    )


@router.delete("/mcp")
async def mcp_terminate_session():
    """This server is stateless; session termination is not supported (spec-optional)."""
    return Response(status_code=405, headers={"Allow": "GET, POST"})


def _scopes_supported() -> list[str]:
    return sorted({tool.scope for tool in TOOL_REGISTRY.values()})


@well_known_router.get("/.well-known/oauth-protected-resource")
@well_known_router.get("/.well-known/oauth-protected-resource/integrations/mcp")
async def protected_resource_metadata(request: Request):
    """RFC 9728 protected-resource metadata for the MCP endpoint."""
    base = _public_base(request)
    return JSONResponse(
        content={
            "resource": f"{base}/integrations/mcp",
            "authorization_servers": [base],
            "bearer_methods_supported": ["header"],
            "scopes_supported": _scopes_supported(),
            "resource_name": "CareerOS",
        }
    )


@well_known_router.get("/.well-known/oauth-authorization-server")
async def authorization_server_metadata(request: Request):
    """RFC 8414 authorization-server metadata (public PKCE client, S256 only)."""
    base = _public_base(request)
    return JSONResponse(
        content={
            "issuer": base,
            "authorization_endpoint": f"{base}/integrations/authorize",
            "token_endpoint": f"{base}/integrations/token",
            "scopes_supported": _scopes_supported(),
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": ["none"],
        }
    )
