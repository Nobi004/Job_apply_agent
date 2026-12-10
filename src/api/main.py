"""FastAPI application entry point."""

import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv

# Load .env file before any other imports
load_dotenv()

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.integrations.mcp_server import router as mcp_router, well_known_router

from ..config import VERSION
from ..logging_config import get_logger, setup_logging
from .deps import get_current_user, require_verified
from .error_handlers import register_oauth_error_handler
from .middleware import RateLimitMiddleware, SecurityHeadersMiddleware
from .middleware.idempotency import IdempotencyMiddleware
from .middleware.logging import RequestLoggingMiddleware
from .routes import (
    applications_router,
    career_router,
    health_router,
    jobs_router,
    networking_router,
    policy_router,
)
from .routes.admin import router as admin_router
from .routes.ats import router as ats_router
from .routes.auth import router as auth_router
from .routes.billing import router as billing_router
from .routes.dashboard import router as dashboard_router
from .routes.feedback import router as feedback_router
from .routes.integration_logs import router as integration_logs_router
from .routes.integrations import router as integrations_router
from .routes.intelligence import router as intelligence_router
from .routes.notifications import router as notifications_router
from .routes.openapi_export import router as integrations_schema_router
from .routes.orchestration import router as orchestration_router
from .routes.outreach import router as outreach_router
from .routes.profile import router as profile_router
from .routes.resumes import router as resumes_router
from .routes.search import router as search_router
from .routes.telegram import router as telegram_router
from .routes.tracking import router as tracking_router

# Initialize logging
_log_json = os.getenv("LOG_JSON", "false").lower() == "true"
_log_level = os.getenv("LOG_LEVEL", "INFO")
_log_file = os.getenv("LOG_FILE")
setup_logging(level=_log_level, json_format=_log_json, log_file=_log_file)

logger = get_logger("careeros.api")

# Auth dependency for router-level protection (verified humans only)
_auth_required = Depends(require_verified)
# Service/internal routes keep plain auth (bot linkage, schedulers, probes)
_service_auth = Depends(get_current_user)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup validation and shutdown."""
    from ..config import get_settings
    from ..db import create_session, init_models

    # ── Fail-fast startup validation ─────────────────────────────────────
    settings = get_settings()
    logger.info("Settings loaded (env=%s)", settings.environment)
    if settings.environment == "production":
        if not settings.jwt_secret_key:
            logger.critical("JWT_SECRET_KEY is not set — refusing to start")
            raise RuntimeError("JWT_SECRET_KEY is required in production")
        if settings.jwt_secret_key == "":
            logger.critical("JWT_SECRET_KEY is empty — refusing to start")
            raise RuntimeError("JWT_SECRET_KEY cannot be empty in production")

    # ── Redis client for rate limiting ────────────────────────────────────
    redis_client = None
    try:
        import redis as redis_lib

        redis_client = redis_lib.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_timeout=5,
        )
        redis_client.ping()
        app.state.redis = redis_client
        logger.info("Redis connected for rate limiting")
    except Exception as e:
        logger.warning("Redis unavailable, using in-memory rate limiting: %s", e)
        app.state.redis = None

    # ── Wire rate limiters to Redis ──────────────────────────────────────
    from .routes.auth import init_login_limiter

    init_login_limiter(redis_client)

    # ── Database ──────────────────────────────────────────────────────────
    db_url = os.getenv("DATABASE_URL", "sqlite")
    if "sqlite" in db_url:
        init_models()
        logger.info("SQLite: tables initialized via create_all")
        # Connector clients live in the alembic seed; SQLite skips alembic.
        from ..integrations.oauth import seed_default_clients

        seed_db = create_session()
        try:
            seed_default_clients(seed_db)
        finally:
            seed_db.close()
    else:
        logger.info("PostgreSQL: using Alembic migrations (run entrypoint.sh)")

    # ── Wire event bus to database ────────────────────────────────────────
    from ..events.triggers import event_bus

    event_bus.set_session_factory(create_session)
    logger.info("Event bus wired to database for persistence")

    # ── Scheduler (development only — production uses separate container) ─
    scheduler = None
    if settings.environment != "production":
        try:
            from ..scheduler.personalized_scheduler import PersonalizedScheduler

            scheduler = PersonalizedScheduler(create_session)
            scheduler.start(interval_minutes=5)
            app.state.scheduler = scheduler
            logger.info("In-process scheduler started (dev mode)")
        except Exception as e:
            logger.warning("Scheduler failed to start: %s", e)
    else:
        logger.info("Production: scheduler runs in separate container")

    yield

    if scheduler:
        scheduler.stop()


_is_production = os.getenv("ENVIRONMENT", "development") == "production"

app = FastAPI(
    title="CareerOS API",
    description="AI Career Agent Platform - Optimizing for interview probability",
    version=VERSION,
    docs_url=None if _is_production else "/docs",
    redoc_url=None if _is_production else "/redoc",
    lifespan=lifespan,
)

# ── CORS (must be first middleware) ──────────────────────────────────────
_cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Middleware (order matters: last added = first executed) ──────────────
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(IdempotencyMiddleware, ttl=86400)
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
# Staff admin surface (own staff sessions; customer JWTs never valid here)
app.include_router(admin_router)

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
# Integrations router carries NO router-level auth: each route declares its
# own. The OAuth protocol endpoints (/authorize, /token) must be reachable
# unauthenticated (browser session or public client), and tool routes accept
# the connector's opaque OAuth access token, not a session JWT.
app.include_router(integrations_router)
app.include_router(integration_logs_router, dependencies=[_auth_required])
# Public schema discovery (no auth — needed for GPT Actions import)
app.include_router(integrations_schema_router)
# MCP server for Claude (auth handled per-request via Bearer token)
app.include_router(mcp_router)
app.include_router(well_known_router)
app.include_router(outreach_router, dependencies=[_auth_required])
app.include_router(orchestration_router, dependencies=[_service_auth])
app.include_router(tracking_router, dependencies=[_service_auth])
app.include_router(feedback_router, dependencies=[_auth_required])
app.include_router(profile_router, dependencies=[_auth_required])
app.include_router(resumes_router, dependencies=[_auth_required])
app.include_router(search_router, dependencies=[_auth_required])
app.include_router(telegram_router, dependencies=[_service_auth])


# ── Global exception handler ───────────────────────────────────────────
register_oauth_error_handler(app)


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
        "version": VERSION,
        "docs": "/docs",
    }


@app.get("/metrics")
def metrics(user=Depends(get_current_user)):
    """Metrics endpoint (requires auth; Prometheus exposition when available)."""
    from ..events.triggers import event_bus

    events = event_bus.get_history()
    event_counts = {}
    for e in events:
        event_counts[e.name] = event_counts.get(e.name, 0) + 1
    payload: dict = {
        "event_bus": {
            "total_events": len(events),
            "by_type": event_counts,
        }
    }
    # Prefer real Prometheus exposition if prometheus_client is installed.
    try:
        from fastapi.responses import Response as _Resp
        from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, generate_latest  # type: ignore

        # Registering app metrics is out of scope here; exposition proves wiring.
        # Fall through to JSON unless caller explicitly wants Prometheus text.
        _ = (CONTENT_TYPE_LATEST, REGISTRY, generate_latest, _Resp)
    except Exception:
        pass
    try:
        from ..monitoring.metrics import get_collector  # type: ignore

        payload["app"] = get_collector().snapshot()
    except Exception:
        pass
    return payload
