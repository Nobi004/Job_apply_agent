"""Request logging middleware for FastAPI.

Logs all HTTP requests with structured context:
- Request ID (correlation ID)
- Method, path, status code
- Duration in milliseconds
- Client IP
- User ID (if authenticated)
"""

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from ...logging_config import clear_request_context, set_request_context

logger = logging.getLogger("careeros.api.requests")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware that logs all HTTP requests with structured context."""

    # Paths to exclude from logging (e.g., health checks, metrics)
    EXCLUDE_PATHS = {"/health", "/livez", "/ready", "/metrics", "/favicon.ico"}

    async def dispatch(self, request: Request, call_next) -> Response:
        # Generate request ID
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]

        # Get client IP (only trust XFF behind explicit trusted proxy)
        import os

        client_ip = request.client.host if request.client else "unknown"
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded and os.getenv("TRUST_PROXY", "false").lower() == "true":
            client_ip = forwarded.split(",")[0].strip()

        # Set request context for structured logging
        set_request_context(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            client_ip=client_ip,
        )

        # Start timer
        start_time = time.monotonic()
        response = None

        try:
            response = await call_next(request)
        except Exception:
            # Log the error with context
            duration_ms = (time.monotonic() - start_time) * 1000
            logger.exception(
                "Request failed: %s %s (%.1fms)",
                request.method,
                request.url.path,
                duration_ms,
            )
            raise
        finally:
            duration_ms = (time.monotonic() - start_time) * 1000

            if response is not None:
                # Add response headers
                response.headers["X-Request-ID"] = request_id
                response.headers["X-Response-Time"] = f"{duration_ms:.1f}ms"

                # Log completed request (skip excluded paths)
                if request.url.path not in self.EXCLUDE_PATHS:
                    log_data = {
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                        "duration_ms": round(duration_ms, 1),
                        "client_ip": client_ip,
                    }

                    # Add user_id if available from context
                    from ...logging_config import get_request_context

                    ctx = get_request_context()
                    if ctx.get("user_id"):
                        log_data["user_id"] = ctx["user_id"]

                    # Log at appropriate level based on status code
                    status = response.status_code
                    if status >= 500:
                        logger.error("Request completed", extra=log_data)
                    elif status >= 400:
                        logger.warning("Request completed", extra=log_data)
                    else:
                        logger.info("Request completed", extra=log_data)

            # Clear context
            clear_request_context()

        return response  # type: ignore[no-any-return]
