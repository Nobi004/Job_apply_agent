"""OpenAPI schema export for ChatGPT Custom GPT Actions.

Serves /integrations/gpt-schema.json — a static OpenAPI fragment describing
the AI connector tools. Public discovery (no auth); authorization is enforced
per-call on the underlying tool routes.
"""

from __future__ import annotations

from fastapi import APIRouter

from ...integrations.tools import list_tools

router = APIRouter(tags=["integrations"])


@router.get("/gpt-schema.json")
def gpt_schema():
    """OpenAPI 3.0.1 schema for importing into ChatGPT Custom GPT Actions.

    Each path maps to an integration tool. Authorization (Bearer token) is
    enforced per-call; scopes are documented in the x-required-scope extension.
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
                "security": [{"bearerAuth": []}],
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
                "url": "https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net",
                "description": "Production (Azure)",
            },
            {"url": "http://localhost:8000", "description": "Local development"},
        ],
        "paths": paths,
        "components": {
            "securitySchemes": {
                "bearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                    "description": "OAuth2 access token obtained via /integrations/authorize",
                }
            }
        },
        "tags": [{"name": "integrations", "description": "AI connector tools"}],
    }
