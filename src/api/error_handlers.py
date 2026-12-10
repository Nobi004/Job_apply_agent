"""Shared FastAPI exception handlers used by every app entrypoint."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from src.integrations.oauth import OAuthError


def register_oauth_error_handler(app: FastAPI) -> None:
    """RFC 6749 error shape: {error, error_description} with the OAuth status.

    Without this, OAuthError (e.g. a missing/expired connector Bearer token)
    falls through to the catch-all and surfaces as a 500.
    """

    @app.exception_handler(OAuthError)
    async def oauth_error_handler(request: Request, exc: OAuthError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.error, "error_description": exc.description},
        )
