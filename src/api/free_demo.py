"""Isolated Azure F1 free app; the shared public account stays read-only."""

import json
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from src.integrations.mcp_server import router as mcp_router
from src.integrations.oauth import seed_default_clients

from ..auth import hash_password
from ..db import create_session, init_models
from ..models.candidate import CandidateProfile
from ..models.job import Job
from ..models.user import Subscription, User
from .deps import require_verified
from .error_handlers import register_oauth_error_handler
from .free_admin import router as free_admin_router
from .free_features import router as free_features_router
from .middleware import SecurityHeadersMiddleware
from .routes import (
    applications,
    ats,
    auth,
    dashboard,
    feedback,
    health,
    jobs,
    networking,
    notifications,
    policy,
    profile,
    resumes,
    search,
    tracking,
)
from .routes.integration_logs import router as integration_logs_router
from .routes.integrations import router as integrations_router
from .routes.openapi_export import router as integrations_schema_router


def _add_missing_oauth_grant_columns() -> None:
    """Bring a pre-PKCE oauth_grants table up to the current model.

    The demo database under /home/careeros-demo persists across deploys and
    SQLite's create_all never alters existing tables, so grants created by
    older builds lack the PKCE columns and every token-exchange query fails.
    Mirrors the seed_default_clients workaround below (same root cause).
    """
    db = create_session()
    try:
        conn = db.connection()
        cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(oauth_grants)").fetchall()}
        if not cols:  # table not created yet; create_all already made it current
            return
        for column in ("code_challenge", "code_challenge_method"):
            if column not in cols:
                conn.exec_driver_sql(f"ALTER TABLE oauth_grants ADD COLUMN {column} TEXT")
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app):
    if os.getenv("FREE_DEMO") != "true":
        raise RuntimeError("This entrypoint is only for the isolated free demo")
    database = os.environ["DATABASE_URL"]
    if not database.startswith("sqlite:////home/careeros-demo/"):
        raise RuntimeError("Demo database must be isolated under /home/careeros-demo")
    os.makedirs("/home/careeros-demo", exist_ok=True)
    init_models()
    _add_missing_oauth_grant_columns()
    auth.init_login_limiter(None)
    db = create_session()
    try:
        user = db.query(User).filter_by(email="demo@example.com").first()
        if user is None:
            user = User(email="demo@example.com", username="demo", full_name="Demo Candidate",
                        hashed_password=hash_password(os.getenv("FREE_DEMO_PASSWORD") or secrets.token_urlsafe(32)),
                        email_verified_at=datetime.now(timezone.utc))
            db.add(user)
            db.flush()
            db.add(Subscription(user_id=user.id, plan="free"))
            db.add(CandidateProfile(user_id=user.id, name="Demo Candidate", email=user.email))
            for index, title in enumerate(("Python Backend Developer", "Frontend Developer", "Data Analyst")):
                db.add(Job(user_id=user.id, title=title, company_name="Example Company (fictional)",
                           source="demo", location="Remote", remote=True,
                           url=f"https://example.com/demo-job-{index}",
                           description="Fictional sample listing for exploring the CareerOS interface.",
                           tags="Python,SQL,React", employment_type="full-time", total_score=85-index*5))
            db.commit()
        # Connector clients (SQLite create_all never runs the alembic seed).
        seed_default_clients(db)
    finally:
        db.close()
    yield


app = FastAPI(title="CareerOS Free Demo", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(SecurityHeadersMiddleware)
register_oauth_error_handler(app)


@app.middleware("http")
async def demo_policy(request: Request, call_next):
    # Staff routes enforce their own separate session audience and permissions.
    if request.url.path.startswith('/admin/v1/'):
        return await call_next(request)
    # The public shared account stays read-only; personal accounts can use free features.
    allowed = {"/auth/login", "/auth/refresh", "/auth/logout"}
    # /authorize is a GET but issues an OAuth grant — treat it as mutating so
    # the shared demo account cannot connect a connector and write through
    # opaque tokens this middleware cannot decode.
    mutating = request.method not in {"GET", "HEAD", "OPTIONS"} or request.url.path.startswith('/integrations/authorize')
    if mutating and request.url.path not in allowed | {'/telegram/webhook'}:
        from ..auth import decode_access_token
        token = request.headers.get('authorization', '').removeprefix('Bearer ') or request.cookies.get('careeros_at', '')
        payload = decode_access_token(token) if token else None
        if payload:
            from .deps import get_db
            dependency = app.dependency_overrides.get(get_db, get_db)
            generator = dependency()
            db = next(generator)
            try:
                user = db.query(User).filter_by(id=int(payload.get('sub', 0))).first()
                if user and user.email == 'demo@example.com':
                    return JSONResponse(status_code=403, content={'detail': 'The public demo account is read-only. Sign in with Google to use free personal features.'})
            finally:
                generator.close()
    return await call_next(request)


app.include_router(health.router)


@app.get('/demo/release')
def demo_release():
    manifest = Path(__file__).resolve().parents[2] / 'demo-release.json'
    return json.loads(manifest.read_text()) if manifest.exists() else {'sha': 'local'}

# Register only database-backed staff administration; paid integrations stay disabled.
app.include_router(free_admin_router)
session_router = APIRouter()
for route in auth.router.routes:
    if route.path in {"/auth/login", "/auth/refresh", "/auth/logout", "/auth/me", "/auth/demo-login", "/auth/google/login", "/auth/google/callback"}:
        session_router.routes.append(route)
app.include_router(session_router)
app.include_router(free_features_router)
free_search = APIRouter()
for route in search.router.routes:
    if route.path != '/search/now' and 'scheduler' not in route.path:
        free_search.routes.append(route)
free_applications = APIRouter()
for route in applications.router.routes:
    if route.path in {'/applications', '/applications/{app_id}', '/applications/{app_id}/status', '/applications/{app_id}/events', '/applications/recommend-resume', '/applications/analytics/outcomes'}:
        free_applications.routes.append(route)
free_notifications = APIRouter()
for route in notifications.router.routes:
    if route.path != '/notifications/test':
        free_notifications.routes.append(route)
free_analytics = APIRouter()
for route in tracking.router.routes:
    if route.path in {'/tracking/lifecycle', '/tracking/funnel', '/tracking/outcomes', '/tracking/applications/{application_id}/timeline'}:
        free_analytics.routes.append(route)
for route in feedback.router.routes:
    if route.path == '/career/feedback/stats':
        free_analytics.routes.append(route)
for router in (dashboard.router, jobs.router, profile.router, free_applications, ats.router, networking.router, resumes.router, free_search, policy.router, free_notifications, free_analytics):
    app.include_router(router, dependencies=[Depends(require_verified)])

# AI connector (ChatGPT Actions + Claude MCP): each route carries its own auth —
# OAuth protocol endpoints are public, tool routes validate the connector token.
app.include_router(integrations_schema_router)  # GET /gpt-schema.json (public)
app.include_router(integrations_router)
app.include_router(integration_logs_router, dependencies=[Depends(require_verified)])
app.include_router(mcp_router)


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def unavailable(path: str):
    return JSONResponse(status_code=403, content={"detail": "This endpoint is not available in free mode; no paid services are enabled."})
