"""MCP (Model Context Protocol) server for Claude connector.

Exposes /integrations/mcp as a streamable HTTP endpoint. Claude clients
connect here to discover and call CareerOS tools via JSON-RPC 2.0.

Auth: clients send their OAuth access token in the Authorization header
(Bearer). The token is validated against oauth_grants on every request.
"""

from __future__ import annotations

import inspect
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from .oauth import OAuthError, validate_token
from .services import IntegrationServiceError, log_command
from .tools import get_tool, tools_for_scopes

router = APIRouter(prefix="/integrations", tags=["integrations"])

# MCP error codes
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


def _make_result(result: Any, req_id: Any) -> dict:
    return {"jsonrpc": "2.0", "result": result, "id": req_id}


def _make_error(code: int, message: str, req_id: Any) -> dict:
    return {"jsonrpc": "2.0", "error": {"code": code, "message": message}, "id": req_id}


def _bearer_token(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.startswith("Bearer "):
        return auth[len("Bearer ") :]
    return None


async def _validate_bearer(db, request: Request) -> dict:
    token = _bearer_token(request)
    if not token:
        raise OAuthError("invalid_request", "Missing Bearer token", status_code=401)
    return validate_token(db, token=token)


async def _handle_rpc(request: Request, db) -> dict:
    try:
        body = await request.json()
    except Exception:
        return _make_error(PARSE_ERROR, "Parse error", None)

    req_id = body.get("id")
    method = body.get("method")
    params = body.get("params") or {}

    # Authenticate on every method
    try:
        token_info = await _validate_bearer(db, request)
    except OAuthError as e:
        return _make_error(INVALID_REQUEST, e.description, req_id)

    user_id = token_info["user_id"]
    granted = {s for s in token_info["scopes"].split(",") if s}

    if method == "initialize":
        return _make_result(
            {
                "protocolVersion": "2024-11-05",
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

        import time as _time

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
            return _make_error(INVALID_PARAMS, str(e), req_id)
        except Exception as e:
            status = "error"
            error_message = str(e)
            result_value = {"error": str(e)}
            return _make_error(INTERNAL_ERROR, str(e), req_id)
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

    db = next(_get_db())
    try:
        result = await _handle_rpc(request, db)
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
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "careeros", "version": "1.0.0"},
            },
            "id": None,
        }
    )
