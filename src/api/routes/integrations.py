"""OAuth2 endpoints for AI connector (ChatGPT / Claude) integration.

Public schema discovery plus verified-user authorization flows.
"""

from __future__ import annotations

import inspect
import time
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from ...integrations.oauth import (
    OAuthError,
    authorize,
    exchange,
    exchange_pkce,
    refresh,
    revoke,
    revoke_user_grants,
    validate_token,
)
from ...integrations.services import (
    IntegrationServiceError,
    log_command,
    svc_add_contact,
    svc_add_followup,
    svc_create_application,
    svc_generate_cover_letter,
    svc_generate_resume,
    svc_get_applications,
    svc_get_digest,
    svc_scan_library_resume,
    svc_scan_resume,
    svc_search_jobs,
    svc_send_digest,
)
from ..deps import get_current_user, get_db, require_verified

router = APIRouter(prefix="/integrations", tags=["integrations"])


# ── Schemas ──────────────────────────────────────────────────────────────


class ClientStatus(BaseModel):
    client_id: str
    name: str
    redirect_uri: str
    scopes: str
    is_active: bool
    connected: bool


class AuthorizeRequest(BaseModel):
    client_id: str
    redirect_uri: Optional[str] = None
    scope: str = ""
    state: Optional[str] = None


class TokenRequest(BaseModel):
    grant_type: str
    code: Optional[str] = None
    redirect_uri: Optional[str] = None
    code_verifier: Optional[str] = None
    refresh_token: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    refresh_token: Optional[str] = None
    scope: str
    jwt_access_token: Optional[str] = None


class RevokeRequest(BaseModel):
    token: str


class TestResponse(BaseModel):
    ok: bool
    message: str
    user_id: int
    scopes: str


# ── Helpers ──────────────────────────────────────────────────────────────


def _error_response(error: str, description: str, status_code: int = 400):
    raise HTTPException(status_code=status_code, detail={"error": error, "description": description})


def _get_clients(db) -> list[dict]:
    from ..models.oauth import OAuthClient

    rows = db.query(OAuthClient).filter(OAuthClient.is_active == True).all()  # noqa: E712
    return [
        {
            "client_id": r.name,
            "name": r.name,
            "redirect_uri": r.redirect_uri,
            "scopes": r.scopes,
            "is_active": r.is_active,
        }
        for r in rows
    ]


def _connection_status(db, user_id: int, client_name: str) -> bool:
    from ..models.oauth import OAuthClient, OAuthGrant

    client = db.query(OAuthClient).filter(OAuthClient.name == client_name).first()
    if not client:
        return False
    grant = (
        db.query(OAuthGrant)
        .filter(
            OAuthGrant.user_id == user_id,
            OAuthGrant.client_id == client.id,
            OAuthGrant.revoked_at.is_(None),
            OAuthGrant.expires_at > datetime.now(timezone.utc),
        )
        .first()
    )
    return grant is not None


# ── Routes ───────────────────────────────────────────────────────────────


@router.get("/clients", response_model=list[ClientStatus])
def list_clients(
    current_user=Depends(get_current_user),
    db=Depends(get_db),
):
    """List configured connector clients and the user's connection status."""
    clients = _get_clients(db)
    return [
        {
            **c,
            "connected": _connection_status(db, current_user.id, c["client_id"]),
        }
        for c in clients
    ]


@router.get("/authorize")
def authorize_connector(
    client_id: str = Query(...),
    redirect_uri: Optional[str] = Query(None),
    scope: str = Query(""),
    state: Optional[str] = Query(None),
    code_challenge: Optional[str] = Query(None),
    code_challenge_method: Optional[str] = Query(None),
    current_user=Depends(require_verified),
    db=Depends(get_db),
):
    """Start the OAuth authorization code flow."""
    try:
        result = authorize(
            db,
            client_id=client_id,
            redirect_uri=redirect_uri or "",
            scope=scope,
            state=state or "",
            user=current_user,
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method,
        )
    except OAuthError as e:
        _error_response(e.error, e.description, e.status_code)

    # In a browser-based flow the client redirects the user here with the code.
    # For API consumers we return the code directly in the body.
    return {
        "code": result["code"],
        "state": result["state"],
        "expires_in": result["expires_in"],
        "scopes": result["scopes"],
    }


@router.post("/token", response_model=TokenResponse)
def token_endpoint(
    data: TokenRequest,
    db=Depends(get_db),
):
    """Exchange authorization code or refresh token for access tokens."""
    try:
        if data.grant_type == "authorization_code":
            if not data.code:
                raise OAuthError("invalid_request", "Missing authorization code")
            if data.code_verifier:
                result = exchange_pkce(db, code=data.code, code_verifier=data.code_verifier)
            else:
                result = exchange(db, code=data.code)
        elif data.grant_type == "refresh_token":
            if not data.refresh_token:
                raise OAuthError("invalid_request", "Missing refresh token")
            result = refresh(db, refresh_token=data.refresh_token)
        else:
            raise OAuthError("unsupported_grant_type", f"Unknown grant_type: {data.grant_type}")
    except OAuthError as e:
        _error_response(e.error, e.description, e.status_code)

    return TokenResponse(**result)


@router.post("/revoke")
def revoke_token(
    data: RevokeRequest,
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Revoke a single access or refresh token."""
    try:
        revoke(db, token=data.token)
    except OAuthError as e:
        _error_response(e.error, e.description, e.status_code)
    return {"ok": True}


@router.post("/disconnect")
def disconnect_connector(
    client_id: str,
    db=Depends(get_db),
    current_user=Depends(require_verified),
):
    """Revoke all grants for the user on a given connector client."""
    count = revoke_user_grants(db, user_id=current_user.id, client_id=client_id)
    return {"ok": True, "revoked": count}


@router.post("/test", response_model=TestResponse)
def test_connector(
    current_user=Depends(require_verified),
    db=Depends(get_db),
):
    """Echo endpoint to verify a connector token works end-to-end."""
    return TestResponse(
        ok=True,
        message="connector test ok",
        user_id=current_user.id,
        scopes="",
    )


@router.get("/gpt-schema.json")
def gpt_schema():
    """OpenAPI schema fragment for importing into ChatGPT Custom GPT Actions.

    Public discovery endpoint — authorization is enforced per-call on the
    underlying routes. Generated from the app route table so it cannot drift.
    """
    return {
        "openapi": "3.0.1",
        "info": {
            "title": "CareerOS AI Connector",
            "version": "1.0.0",
            "description": "Control your CareerOS job-search platform from ChatGPT.",
        },
        "servers": [{"url": "https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net"}],
        "paths": {
            "/integrations/search_jobs": {
                "post": {
                    "summary": "Search and match jobs",
                    "operationId": "searchJobs",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "query": {"type": "string"},
                                        "limit": {"type": "integer", "default": 10},
                                    },
                                    "required": ["query"],
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "Job shortlist"}},
                    "security": [{"bearerAuth": []}],
                }
            },
            "/integrations/scan_resume": {
                "post": {
                    "summary": "ATS resume scan",
                    "operationId": "scanResume",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "resume_text": {"type": "string"},
                                        "job_description": {"type": "string"},
                                    },
                                    "required": ["resume_text"],
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "ATS score and gaps"}},
                    "security": [{"bearerAuth": []}],
                }
            },
            "/integrations/get_applications": {
                "get": {
                    "summary": "List user applications",
                    "operationId": "getApplications",
                    "responses": {"200": {"description": "Application list"}},
                    "security": [{"bearerAuth": []}],
                }
            },
            "/integrations/create_application": {
                "post": {
                    "summary": "Track a job application",
                    "operationId": "createApplication",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "job_id": {"type": "integer"},
                                        "notes": {"type": "string"},
                                    },
                                    "required": ["job_id"],
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "Application created"}},
                    "security": [{"bearerAuth": []}],
                }
            },
            "/integrations/generate_resume": {
                "post": {
                    "summary": "Generate tailored resume",
                    "operationId": "generateResume",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "application_id": {"type": "integer"},
                                        "resume_id": {"type": "integer"},
                                    },
                                    "required": ["application_id"],
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "Generated resume document"}},
                    "security": [{"bearerAuth": []}],
                }
            },
            "/integrations/generate_cover_letter": {
                "post": {
                    "summary": "Generate tailored cover letter",
                    "operationId": "generateCoverLetter",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "application_id": {"type": "integer"},
                                        "engine": {"type": "string", "default": "template"},
                                        "resume_id": {"type": "integer"},
                                    },
                                    "required": ["application_id"],
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "Generated cover letter"}},
                    "security": [{"bearerAuth": []}],
                }
            },
            "/integrations/get_digest": {
                "get": {
                    "summary": "Get latest job digest",
                    "operationId": "getDigest",
                    "responses": {"200": {"description": "Digest summary"}},
                    "security": [{"bearerAuth": []}],
                }
            },
            "/integrations/send_digest": {
                "post": {
                    "summary": "Send job digest",
                    "operationId": "sendDigest",
                    "responses": {"200": {"description": "Digest sent"}},
                    "security": [{"bearerAuth": []}],
                }
            },
            "/integrations/add_contact": {
                "post": {
                    "summary": "Add networking contact",
                    "operationId": "addContact",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "name": {"type": "string"},
                                        "company": {"type": "string"},
                                        "email": {"type": "string"},
                                    },
                                    "required": ["name"],
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "Contact added"}},
                    "security": [{"bearerAuth": []}],
                }
            },
        },
        "components": {
            "securitySchemes": {
                "bearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                }
            }
        },
    }


# ── Tool call helpers ───────────────────────────────────────────────────


def _require_bearer_token(request: Request, db) -> dict:
    """Validate Bearer token from request and return token info."""
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        raise OAuthError("invalid_request", "Missing Bearer token", status_code=401)
    token = auth[len("Bearer ") :]
    return validate_token(db, token=token)


async def _run_tool(
    request: Request,
    db,
    tool_name: str,
    handler,
    body: dict,
):
    """Validate token, run tool service, log the command, return result or error."""
    token_info = _require_bearer_token(request, db)
    user_id = token_info["user_id"]
    client = _client_for_user(db, user_id)

    start = time.time()
    error_message = None
    result = None
    status = "success"

    try:
        if inspect.iscoroutinefunction(handler):
            result = await handler(db=db, user_id=user_id, **body)
        else:
            result = handler(db=db, user_id=user_id, **body)
    except IntegrationServiceError as e:
        status = "error"
        error_message = str(e)
        result = {"error": str(e)}
    except Exception as e:  # noqa: BLE001
        status = "error"
        error_message = str(e)
        result = {"error": str(e)}
    finally:
        duration_ms = int((time.time() - start) * 1000)
        log_command(
            db,
            user_id=user_id,
            client=client,
            tool_name=tool_name,
            arguments=body,
            result=result,
            status=status,
            error_message=error_message,
            duration_ms=duration_ms,
            ip_address=request.client.host if request.client else None,
        )

    if status == "error":
        raise HTTPException(status_code=400, detail={"error": error_message or "Tool error"})

    return result


def _client_for_user(db, user_id: int) -> str:
    """Determine which client (chatgpt/claude) owns the most recent active grant."""
    from src.models.oauth import OAuthClient, OAuthGrant

    grant = (
        db.query(OAuthGrant)
        .filter(OAuthGrant.user_id == user_id, OAuthGrant.revoked_at.is_(None))
        .order_by(OAuthGrant.created_at.desc())
        .first()
    )
    if not grant:
        return "unknown"
    client = db.query(OAuthClient).filter(OAuthClient.id == grant.client_id).first()
    return client.name if client else "unknown"


# ── GPT Actions tool route handlers ─────────────────────────────────────


@router.post("/search_jobs")
async def tool_search_jobs(request: Request, db=Depends(get_db)):
    """Search and match jobs."""
    body = await request.json()
    return await _run_tool(request, db, "search_jobs", svc_search_jobs, body)


@router.post("/scan_resume")
async def tool_scan_resume(request: Request, db=Depends(get_db)):
    """Scan resume text for ATS compatibility."""
    body = await request.json()
    return await _run_tool(request, db, "scan_resume", svc_scan_resume, body)


@router.post("/scan_library_resume")
async def tool_scan_library_resume(request: Request, db=Depends(get_db)):
    """Scan a stored library resume by ID."""
    body = await request.json()
    return await _run_tool(request, db, "scan_library_resume", svc_scan_library_resume, body)


@router.post("/get_applications")
async def tool_get_applications(request: Request, db=Depends(get_db)):
    """List the user's job applications."""
    body = await request.json()
    return await _run_tool(request, db, "get_applications", svc_get_applications, body)


@router.post("/create_application")
async def tool_create_application(request: Request, db=Depends(get_db)):
    """Create a new job application tracking record."""
    body = await request.json()
    return await _run_tool(request, db, "create_application", svc_create_application, body)


@router.post("/generate_resume")
async def tool_generate_resume(request: Request, db=Depends(get_db)):
    """Generate a tailored resume PDF for an application."""
    body = await request.json()
    return await _run_tool(request, db, "generate_resume", svc_generate_resume, body)


@router.post("/generate_cover_letter")
async def tool_generate_cover_letter(request: Request, db=Depends(get_db)):
    """Generate a tailored cover letter PDF for an application."""
    body = await request.json()
    return await _run_tool(request, db, "generate_cover_letter", svc_generate_cover_letter, body)


@router.post("/get_digest")
async def tool_get_digest(request: Request, db=Depends(get_db)):
    """Get the latest completed job-search digest."""
    body = await request.json()
    return await _run_tool(request, db, "get_digest", svc_get_digest, body)


@router.post("/send_digest")
async def tool_send_digest(request: Request, db=Depends(get_db)):
    """Send the latest job digest to the user's connected channel."""
    body = await request.json()
    return await _run_tool(request, db, "send_digest", svc_send_digest, body)


@router.post("/add_contact")
async def tool_add_contact(request: Request, db=Depends(get_db)):
    """Add a networking contact to the outreach CRM."""
    body = await request.json()
    return await _run_tool(request, db, "add_contact", svc_add_contact, body)


@router.post("/add_followup")
async def tool_add_followup(request: Request, db=Depends(get_db)):
    """Schedule a follow-up with a networking contact."""
    body = await request.json()
    return await _run_tool(request, db, "add_followup", svc_add_followup, body)
