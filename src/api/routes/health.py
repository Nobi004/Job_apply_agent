"""Health check routes."""
import time
import platform
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ...db import check_db_health
from ..deps import get_db
from ...config import VERSION

router = APIRouter()

_start_time = time.time()

APP_VERSION = VERSION


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Full health check — verifies DB connectivity and returns system info."""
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


@router.get("/version")
def version():
    return {"version": APP_VERSION, "name": "CareerOS"}
