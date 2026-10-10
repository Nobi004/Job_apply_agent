"""Staff administration backed only by the existing SQLite database.

Register an explicit subset of the full admin API at the paths used by the
frontend proxy. Paid integrations, exports and schedules remain unavailable.
"""

from fastapi import APIRouter, Depends, HTTPException, Request

from .middleware.rate_limiter import RateLimiter
from .routes.admin import router as full_router

router = APIRouter()
login_limiter = RateLimiter(max_requests=5, window_seconds=900)


def limit_staff_auth(request: Request):
    ip = request.client.host if request.client else "unknown"
    limited, retry = login_limiter.is_rate_limited("free-admin:" + ip)
    if limited:
        raise HTTPException(429, "Too many staff authentication attempts", headers={"Retry-After": str(retry)})


ALLOWED_PATHS = {
    "/auth/login", "/auth/logout", "/auth/step-up",
    "/auth/mfa/setup", "/auth/mfa/enable", "/auth/mfa/recover",
    "/users", "/users/{user_id}/overview", "/users/{user_id}/effective-access",
    "/users/{user_id}/usage", "/users/{user_id}/reveal",
    "/search-runs/{run_id}", "/applications/{app_id}/trace", "/audit-events",
    "/staff/sessions/{session_id}/revoke", "/cases", "/cases/{case_id}/events",
    "/cases/{case_id}/compensate", "/commands/preview", "/commands",
    "/commands/{command_id}", "/approvals/{command_id}/decisions",
    "/metrics", "/metrics/{metric_id}", "/dashboards/founder", "/dashboards/operations",
}

for route in full_router.routes:
    suffix = route.path.removeprefix("/api/admin/v1")
    if suffix in ALLOWED_PATHS:
        dependencies = list(route.dependencies)
        if suffix in {"/auth/login", "/auth/mfa/recover", "/auth/step-up"}:
            dependencies.append(Depends(limit_staff_auth))
        router.add_api_route(
            "/admin/v1" + suffix, route.endpoint, methods=list(route.methods),
            response_model=route.response_model, status_code=route.status_code,
            dependencies=dependencies, tags=["free-admin"],
        )
