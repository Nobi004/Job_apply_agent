"""OpenAPI schema export for ChatGPT Custom GPT Actions.

Serves /gpt-schema.json — a static OpenAPI fragment describing the AI
connector tools. Public discovery (no auth); authorization is enforced
per-call on the underlying tool routes.
"""

from __future__ import annotations

import os

from fastapi import APIRouter

from ...integrations.tools import list_tools

router = APIRouter(tags=["integrations"])

PRODUCTION_API_URL = (
    "https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net"
)

# Keep in sync with the client scopes seeded in alembic z1y2x3w4v5u6.
ALL_SCOPES = [
    "jobs:read",
    "jobs:write",
    "ats:scan",
    "applications:read",
    "applications:write",
    "documents:generate",
    "digest:read",
    "digest:write",
    "outreach:write",
]


def _authorization_url() -> str:
    """Browser authorization endpoint on the frontend origin.

    The session cookie is issued on the frontend origin (browser API traffic
    goes through its /api rewrite), so ChatGPT must open the authorize URL
    there for the signed-in session to be visible.
    """
    frontend = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
    return f"{frontend}/api/integrations/authorize"


@router.get("/gpt-schema.json")
def gpt_schema():
    """OpenAPI 3.0.1 schema for importing into ChatGPT Custom GPT Actions.

    Each path maps to an integration tool. Authentication is OAuth 2.0
    (authorization code + PKCE); ChatGPT reads the oauth2 security scheme
    below to pre-fill its action authentication form. The issued access
    token is sent per-call as a Bearer token, and each operation declares
    its required scope in the oauth2 security requirement.
    """
    tools = list_tools()
    paths = {}
    for t in tools:
        name = t["name"]
        schema = t["input_schema"]
        paths[f"/integrations/{name}"] = {
            "post": {
                "summary": t["description"],
                "operationId": name,
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": schema,
                        }
                    },
                },
                "responses": {
                    "200": {
                        "description": f"{name} result",
                        "content": {
                            "application/json": {
                                "schema": {"type": "object"},
                            }
                        },
                    },
                    "400": {"description": "Bad request"},
                    "401": {"description": "Unauthorized"},
                    "403": {"description": "Insufficient scope"},
                },
                "security": [{"oauth2": [t["scope"]]}],
                "x-required-scope": t["scope"],
            }
        }

    return {
        "openapi": "3.0.1",
        "info": {
            "title": "CareerOS AI Connector",
            "version": "1.0.0",
            "description": "Control your CareerOS job-search platform from ChatGPT Custom GPT Actions or Claude MCP.",
        },
        "servers": [
            {
                "url": PRODUCTION_API_URL,
                "description": "Production (Azure)",
            },
            {"url": "http://localhost:8000", "description": "Local development"},
        ],
        "paths": paths,
        "components": {
            "securitySchemes": {
                "oauth2": {
                    "type": "oauth2",
                    "flows": {
                        "authorizationCode": {
                            "authorizationUrl": _authorization_url(),
                            "tokenUrl": f"{PRODUCTION_API_URL}/integrations/token",
                            "scopes": {s: s for s in ALL_SCOPES},
                        }
                    },
                },
                "bearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                    "description": "OAuth2 access token obtained via /integrations/authorize",
                },
            }
        },
        "tags": [{"name": "integrations", "description": "AI connector tools"}],
    }
