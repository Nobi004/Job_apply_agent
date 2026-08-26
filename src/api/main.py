"""FastAPI application entry point."""
import os

from fastapi import FastAPI

from .routes import (
    health_router,
    jobs_router,
    applications_router,
    career_router,
    networking_router,
    policy_router,
)
from .routes.auth import router as auth_router
from .routes.billing import router as billing_router
from .routes.dashboard import router as dashboard_router
from .routes.notifications import router as notifications_router
from .routes.ats import router as ats_router
from .routes.intelligence import router as intelligence_router
from .routes.outreach import router as outreach_router
from .routes.orchestration import router as orchestration_router
from .middleware import RateLimitMiddleware, SecurityHeadersMiddleware

app = FastAPI(
    title="CareerOS API",
    description="AI Career Agent Platform - Optimizing for interview probability",
    version="6.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── Middleware (order matters: last added = first executed) ──────────────
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware, max_requests=100, window_seconds=60)

# ── Sentry (optional) ───────────────────────────────────────────────────
_sentry_dsn = os.environ.get("SENTRY_DSN", "")
if _sentry_dsn:
    try:
        from ..monitoring.sentry_setup import init_sentry
        init_sentry(dsn=_sentry_dsn, environment=os.environ.get("ENVIRONMENT", "production"))
    except Exception:
        pass

# ── Routers ─────────────────────────────────────────────────────────────
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(billing_router)
app.include_router(dashboard_router)
app.include_router(jobs_router)
app.include_router(applications_router)
app.include_router(career_router)
app.include_router(networking_router)
app.include_router(policy_router)
app.include_router(notifications_router)
app.include_router(ats_router)
app.include_router(intelligence_router)
app.include_router(outreach_router)
app.include_router(orchestration_router)


@app.get("/")
def root():
    return {
        "name": "CareerOS API",
        "version": "6.0.0",
        "docs": "/docs",
    }
