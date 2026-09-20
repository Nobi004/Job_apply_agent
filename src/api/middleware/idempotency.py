"""Idempotency key middleware for write operations."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)

# HTTP methods that should support idempotency keys
_IDEMPOTENT_METHODS = {"POST", "PUT", "PATCH"}

# Paths to exclude from idempotency (auth endpoints, health checks)
_EXCLUDED_PATHS = {"/health", "/livez", "/ready", "/version", "/metrics", "/docs", "/redoc"}

# Privileged surfaces must never be response-cached: staff sessions would
# survive revocation via replay, and auth/MFA bodies contain secrets.
# Domain-command idempotency (actor + key, validated server-side) remains
# the mechanism for privileged retries.
_EXCLUDED_PREFIXES = ("/api/admin/", "/auth/")


class IdempotencyMiddleware(BaseHTTPMiddleware):
    """HTTP idempotency key middleware.

    Checks for Idempotency-Key header on write operations.
    Stores responses in Redis with 24h TTL to replay on duplicate requests.
    Falls back to no-op when Redis is unavailable.
    """

    def __init__(self, app, ttl: int = 86400):
        super().__init__(app)
        self.ttl = ttl  # 24 hours default

    def _get_redis_client(self, request: Request):
        """Get Redis client from app.state."""
        return getattr(request.app.state, "redis", None)

    def _get_client_id(self, request: Request) -> str:
        """Get a client identifier for namespacing idempotency keys."""
        # Use auth header if available, otherwise fall back to IP
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return hashlib.sha256(auth.encode()).hexdigest()[:16]
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            ip = forwarded.split(",")[0].strip()
        else:
            ip = request.client.host if request.client else "unknown"
        return hashlib.sha256(ip.encode()).hexdigest()[:16]

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Only handle idempotent methods
        if request.method not in _IDEMPOTENT_METHODS:
            return await call_next(request)  # type: ignore[no-any-return]

        # Skip excluded paths
        if request.url.path in _EXCLUDED_PATHS:
            return await call_next(request)  # type: ignore[no-any-return]

        # Privileged surfaces bypass response caching entirely (auth runs inside).
        if request.url.path.startswith(_EXCLUDED_PREFIXES):
            return await call_next(request)  # type: ignore[no-any-return]

        # Check for idempotency key
        idempotency_key = request.headers.get("Idempotency-Key")
        if not idempotency_key:
            return await call_next(request)  # type: ignore[no-any-return]

        redis = self._get_redis_client(request)
        if not redis:
            # No Redis — process normally, no caching
            return await call_next(request)  # type: ignore[no-any-return]

        # Build cache key
        client_id = self._get_client_id(request)
        cache_key = f"idem:{client_id}:{idempotency_key}"

        try:
            # Check if we already processed this key
            cached = redis.get(cache_key)
            if cached:
                data = json.loads(cached)
                logger.info("Idempotent replay for key: %s", idempotency_key)
                return Response(
                    content=data["body"],
                    status_code=data["status_code"],
                    headers=data.get("headers", {}),
                    media_type=data.get("media_type", "application/json"),
                )

            # Process the request
            response = await call_next(request)
            handler_ran = True

            # Only cache successful responses (2xx)
            if 200 <= response.status_code < 300:
                # Read the response body
                body = b""
                async for chunk in response.body_iterator:
                    body += chunk if isinstance(chunk, bytes) else chunk.encode()

                # Cache the response
                cache_data = json.dumps(
                    {
                        "body": body.decode("utf-8", errors="replace"),
                        "status_code": response.status_code,
                        "headers": dict(response.headers),
                        "media_type": response.headers.get("content-type", "application/json"),
                    }
                )
                redis.setex(cache_key, self.ttl, cache_data)

                # Return a new response with the body
                return Response(
                    content=body,
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    media_type=response.headers.get("content-type", "application/json"),
                )

            return response  # type: ignore[no-any-return]

        except Exception as e:
            logger.warning("Idempotency middleware error: %s", e)
            if "handler_ran" in locals():
                # The handler already executed: re-invoking would duplicate the
                # side effect. Fail closed so the caller reconciles by key.
                from fastapi.responses import JSONResponse

                return JSONResponse(
                    status_code=503, content={"detail": "Result uncertain; retry with the same Idempotency-Key"}
                )
            # Fail open — process the request normally
            return await call_next(request)  # type: ignore[no-any-return]
