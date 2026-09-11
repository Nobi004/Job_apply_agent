"""Rate limiting middleware for FastAPI."""

from __future__ import annotations

import os
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from .rate_limiter import RateLimiter


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiter middleware with Redis backend and in-memory fallback.

    Limits requests per client IP within a sliding window.
    Uses Redis sorted sets when available, falls back to in-memory dict.
    Redis client is lazily resolved from app.state on each request.
    """

    def __init__(self, app, max_requests: int = 100, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._limiter = RateLimiter(
            redis_client=None,
            max_requests=max_requests,
            window_seconds=window_seconds,
        )

    def _get_redis_client(self, request: Request):
        """Get Redis client from app.state (set during lifespan startup)."""
        return getattr(request.app.state, "redis", None)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Tests share one app + one limiter across the whole suite, so the
        # global quota would trip on suite speed alone. Bypass when testing.
        # (Accepts "1": 19 phase6/7/8 test modules set TESTING=1 at import,
        # which overwrites conftest's default long before any request runs.)
        if os.getenv("TESTING", "false").lower() in ("true", "1", "yes", "on"):
            return await call_next(request)  # type: ignore[no-any-return]

        client_ip = self._get_client_ip(request)
        key = f"rate_limit:{client_ip}"

        # Lazily resolve Redis on first request
        if self._limiter._redis is None:
            redis_client = self._get_redis_client(request)
            if redis_client is not None:
                self._limiter._redis = redis_client

        is_limited, retry_after = self._limiter.is_rate_limited(key)

        if is_limited:
            return Response(
                content='{"detail":"Rate limit exceeded. Try again later."}',
                status_code=429,
                media_type="application/json",
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(self.max_requests),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        remaining = max(0, self._limiter.max_requests - self._limiter.count_attempts(key))
        response.headers["X-RateLimit-Limit"] = str(self.max_requests)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response  # type: ignore[no-any-return]

    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def get_usage(self, client_ip: str) -> dict:
        """Get current usage for a client."""
        key = f"rate_limit:{client_ip}"
        count = self._limiter.count_attempts(key)
        return {
            "client_ip": client_ip,
            "requests_in_window": count,
            "max_requests": self.max_requests,
            "window_seconds": self.window_seconds,
            "remaining": max(0, self.max_requests - count),
        }
