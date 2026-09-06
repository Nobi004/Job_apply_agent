"""Health check routes."""
import time
import platform
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from ...db import check_db_health, get_db_stats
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


@router.get("/metrics", response_class=Response)
def metrics():
    """Prometheus-compatible metrics endpoint."""
    uptime = time.time() - _start_time
    db_stats = get_db_stats()

    lines = [
        "# HELP careeros_uptime_seconds Application uptime in seconds",
        "# TYPE careeros_uptime_seconds gauge",
        f"careeros_uptime_seconds {uptime:.1f}",
        "",
        "# HELP careeros_db_pool_size Database pool size",
        "# TYPE careeros_db_pool_size gauge",
        f"careeros_db_pool_size {db_stats.get('pool_size', 0)}",
        "",
        "# HELP careeros_db_pool_checked_in Connections returned to pool",
        "# TYPE careeros_db_pool_checked_in gauge",
        f"careeros_db_pool_checked_in {db_stats.get('checked_in', 0)}",
        "",
        "# HELP careeros_db_pool_checked_out Connections in use",
        "# TYPE careeros_db_pool_checked_out gauge",
        f"careeros_db_pool_checked_out {db_stats.get('checked_out', 0)}",
        "",
        "# HELP careeros_db_pool_overflow Overflow connections",
        "# TYPE careeros_db_pool_overflow gauge",
        f"careeros_db_pool_overflow {db_stats.get('overflow', 0)}",
        "",
        "# HELP careeros_version_info Version info",
        "# TYPE careeros_version_info info",
        f'careeros_version_info{{version="{APP_VERSION}"}} 1',
    ]

    return Response(content="\n".join(lines) + "\n", media_type="text/plain")
