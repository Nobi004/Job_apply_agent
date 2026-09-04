"""FastAPI application entry point."""
import os
from dotenv import load_dotenv

# Load .env file before any other imports
load_dotenv()

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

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
from .routes.tracking import router as tracking_router
from .routes.feedback import router as feedback_router
from .middleware import RateLimitMiddleware, SecurityHeadersMiddleware
from .middleware.logging import RequestLoggingMiddleware
from .deps import get_current_user, require_admin
from ..logging_config import setup_logging, get_logger

# Initialize logging
_log_json = os.getenv("LOG_JSON", "false").lower() == "true"
_log_level = os.getenv("LOG_LEVEL", "INFO")
_log_file = os.getenv("LOG_FILE")
setup_logging(level=_log_level, json_format=_log_json, log_file=_log_file)

logger = get_logger("careeros.api")

# Auth dependency for router-level protection
_auth_required = Depends(get_current_user)

app = FastAPI(
    title="CareerOS API",
    description="AI Career Agent Platform - Optimizing for interview probability",
    version="8.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS (must be first middleware) ──────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Middleware (order matters: last added = first executed) ──────────────
app.add_middleware(RequestLoggingMiddleware)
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
# Public routes (no auth)
app.include_router(health_router)
app.include_router(auth_router)

# Protected routes (require valid JWT)
app.include_router(billing_router, dependencies=[_auth_required])
app.include_router(dashboard_router, dependencies=[_auth_required])
app.include_router(jobs_router, dependencies=[_auth_required])
app.include_router(applications_router, dependencies=[_auth_required])
app.include_router(career_router, dependencies=[_auth_required])
app.include_router(networking_router, dependencies=[_auth_required])
app.include_router(policy_router, dependencies=[_auth_required])
app.include_router(notifications_router, dependencies=[_auth_required])
app.include_router(ats_router, dependencies=[_auth_required])
app.include_router(intelligence_router, dependencies=[_auth_required])
app.include_router(outreach_router, dependencies=[_auth_required])
app.include_router(orchestration_router, dependencies=[_auth_required])
app.include_router(tracking_router, dependencies=[_auth_required])
app.include_router(feedback_router, dependencies=[_auth_required])


# ── Global exception handler ───────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all exception handler — never expose internals."""
    logger.exception("Unhandled exception: %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


@app.get("/")
def root():
    return {
        "name": "CareerOS API",
        "version": "8.0.0",
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    """Basic metrics endpoint for monitoring."""
    from ..events.triggers import event_bus
    events = event_bus.get_history()
    event_counts = {}
    for e in events:
        event_counts[e.name] = event_counts.get(e.name, 0) + 1
    return {
        "event_bus": {
            "total_events": len(events),
            "by_type": event_counts,
        }
    }
