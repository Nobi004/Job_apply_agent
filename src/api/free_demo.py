"""Isolated, read-only Azure F1 demo. Never points at production data."""

import os
import json
from pathlib import Path
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from ..auth import hash_password
from ..db import create_session, init_models
from ..models.candidate import CandidateProfile
from ..models.job import Job
from ..models.user import Subscription, User
from .deps import require_verified
from .middleware import SecurityHeadersMiddleware
from .routes import auth, dashboard, health, jobs, profile, applications


@asynccontextmanager
async def lifespan(app):
    if os.getenv("FREE_DEMO") != "true":
        raise RuntimeError("This entrypoint is only for the isolated free demo")
    database = os.environ["DATABASE_URL"]
    if not database.startswith("sqlite:////home/careeros-demo/"):
        raise RuntimeError("Demo database must be isolated under /home/careeros-demo")
    os.makedirs("/home/careeros-demo", exist_ok=True)
    init_models()
    auth.init_login_limiter(None)
    db = create_session()
    try:
        user = db.query(User).filter_by(email="demo@example.com").first()
        if user is None:
            user = User(email="demo@example.com", username="demo", full_name="Demo Candidate",
                        hashed_password=hash_password("CareerOS-Demo-2026!"),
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
    finally:
        db.close()
    yield


app = FastAPI(title="CareerOS Free Demo", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(SecurityHeadersMiddleware)


@app.middleware("http")
async def demo_policy(request: Request, call_next):
    # Only session operations can mutate this shared, fictional demo account.
    allowed = {"/auth/login", "/auth/refresh", "/auth/logout"}
    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.url.path not in allowed:
        return JSONResponse(status_code=403, content={"detail": "Read-only free demo: changes, live searches, AI, uploads and integrations are disabled."})
    return await call_next(request)


app.include_router(health.router)


@app.get('/demo/release')
def demo_release():
    manifest = Path(__file__).resolve().parents[2] / 'demo-release.json'
    return json.loads(manifest.read_text()) if manifest.exists() else {'sha': 'local'}

# Do not register paid/integration or administrative routes, including GET triggers.
session_router = APIRouter()
for route in auth.router.routes:
    if route.path in {"/auth/login", "/auth/refresh", "/auth/logout", "/auth/me", "/auth/google/login", "/auth/google/callback"}:
        session_router.routes.append(route)
app.include_router(session_router)
for router in (dashboard.router, jobs.router, profile.router, applications.router):
    app.include_router(router, dependencies=[Depends(require_verified)])


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def unavailable(path: str):
    return JSONResponse(status_code=403, content={"detail": "This feature is disabled in the free demo."})
