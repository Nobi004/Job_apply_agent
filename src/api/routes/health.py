"""Health check routes."""

import platform
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ...config import VERSION
from ...db import check_db_health
from ..deps import get_db

router = APIRouter()

_start_time = time.time()

APP_VERSION = VERSION


@router.get("/livez")
def liveness_probe():
    """Liveness probe — process alive. No dependency checks (cheap for orchestrators)."""
    return {"status": "ok", "version": APP_VERSION}


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Liveness probe — verifies DB connectivity and returns system info."""
    health = check_db_health()
    db_ok = health["healthy"]
    uptime_seconds = int(time.time() - _start_time)

    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "error: database connection failed",
        "version": APP_VERSION,
        "uptime_seconds": uptime_seconds,
        "python": platform.python_version(),
        "platform": platform.system(),
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/ready")
def readiness_check(request: Request, db: Session = Depends(get_db)):
    """Readiness probe — verifies all critical dependencies are reachable."""
    dependencies = {}

    db_health = check_db_health()
    dependencies["database"] = "connected" if db_health["healthy"] else "error"

    redis_client = getattr(request.app.state, "redis", None)
    if redis_client:
        try:
            redis_client.ping()
            dependencies["redis"] = "connected"
        except Exception:
            dependencies["redis"] = "error"
    else:
        dependencies["redis"] = "unavailable"

    all_ok = db_health["healthy"] and dependencies.get("redis", "connected") != "error"

    return {
        "status": "ready" if all_ok else "not_ready",
        "dependencies": dependencies,
        "version": APP_VERSION,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/version")
def version():
    return {"version": APP_VERSION, "name": "CareerOS"}
