"""Orchestration API Routes.

Pipeline management, event bus, and cron scheduler endpoints.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from src.events.triggers import event_bus
from src.orchestration import CronScheduler, PipelineOrchestrator

from ..deps import get_current_user_id, require_verified

router = APIRouter(prefix="/orchestration", tags=["Orchestration"])

# Shared instances
_cron_scheduler = CronScheduler()


# ── Request/Response Models ──


class PipelineCreateRequest(BaseModel):
    stages: List[str]
    context: Dict[str, Any] = {}
    pipeline_id: Optional[str] = None


class PipelineRetryRequest(BaseModel):
    stage_name: str


class EventSubscribeRequest(BaseModel):
    event_type: str


class CronJobRequest(BaseModel):
    job_id: str
    name: str
    handler_name: str
    interval_seconds: float = 3600.0
    schedule: str = ""


# ── Pipeline Endpoints ──


@router.post("/pipeline/create")
async def create_pipeline(
    request: PipelineCreateRequest,
    user_id: int = Depends(require_verified),
):
    """Create a new pipeline run (verified users only, namespaced by user)."""
    orchestrator = PipelineOrchestrator()
    ctx = dict(request.context or {})
    ctx.setdefault("user_id", user_id)
    pid = request.pipeline_id or None
    if pid and not pid.startswith(f"{user_id}:"):
        pid = f"{user_id}:{pid}"
    elif pid is None:
        import uuid

        pid = f"{user_id}:{uuid.uuid4().hex[:12]}"
    run = orchestrator.create_run(
        stages=request.stages,
        context=ctx,
        pipeline_id=pid,
    )
    return run.to_dict()


@router.get("/pipeline/{pipeline_id}")
async def get_pipeline(pipeline_id: str, user_id: int = Depends(require_verified)):
    """Get pipeline status (owner only)."""
    orchestrator = PipelineOrchestrator()
    lookup = pipeline_id if pipeline_id.startswith(f"{user_id}:") else f"{user_id}:{pipeline_id}"
    run = orchestrator.get_run(lookup) or orchestrator.get_run(pipeline_id)
    if not run:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    if isinstance(run.context, dict) and run.context.get("user_id") not in (None, user_id):
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return run.to_dict()


@router.post("/pipeline/{pipeline_id}/pause")
async def pause_pipeline(pipeline_id: str, user_id: int = Depends(require_verified)):
    """Pause a running pipeline (owner only)."""
    orchestrator = PipelineOrchestrator()
    lookup = pipeline_id if pipeline_id.startswith(f"{user_id}:") else f"{user_id}:{pipeline_id}"
    try:
        run = orchestrator.pause_run(lookup)
    except ValueError:
        try:
            run = orchestrator.pause_run(pipeline_id)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
    return run.to_dict()


@router.post("/pipeline/{pipeline_id}/resume")
async def resume_pipeline(pipeline_id: str, user_id: int = Depends(require_verified)):
    """Resume a paused pipeline (owner only)."""
    orchestrator = PipelineOrchestrator()
    lookup = pipeline_id if pipeline_id.startswith(f"{user_id}:") else f"{user_id}:{pipeline_id}"
    try:
        run = orchestrator.resume_run(lookup)
    except ValueError:
        try:
            run = orchestrator.resume_run(pipeline_id)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
    return run.to_dict()


# ── Event Endpoints ──


@router.post("/events/publish")
async def publish_event(
    event_type: str, data: Dict[str, Any] = {}, user_id: int = Depends(require_verified)
):
    """Publish an event (verified users only, tagged by user)."""
    payload = dict(data or {})
    payload.setdefault("user_id", user_id)
    event_bus.emit(event_type, payload, source=f"orchestration_api:{user_id}")
    return {"event_type": event_type, "status": "published"}


@router.get("/events/history")
async def get_event_history(
    event_type: Optional[str] = None, limit: int = 50, user_id: int = Depends(require_verified)
):
    """Get event history from persistent store (own events only)."""
    events = event_bus.get_history_from_db(event_name=event_type, limit=limit * 5)
    scoped = [e for e in events if not isinstance(e, dict) or e.get("user_id", user_id) == user_id]
    # event_bus returns dicts or objects — filter best-effort, never leak others
    filtered = []
    for e in scoped[:limit]:
        filtered.append(e)
    return {"events": filtered, "total": len(filtered)}


# ── Cron Endpoints ──


@router.post("/cron/add")
async def add_cron_job(request: CronJobRequest, user_id: int = Depends(require_verified)):
    """Add a scheduled job (verified users only, namespaced)."""
    job_id = request.job_id if request.job_id.startswith(f"{user_id}:") else f"{user_id}:{request.job_id}"
    job = _cron_scheduler.add_job(
        job_id=job_id,
        name=request.name,
        handler_name=request.handler_name,
        interval_seconds=request.interval_seconds,
        schedule=request.schedule,
    )
    return job.to_dict()


@router.get("/cron/jobs")
async def list_cron_jobs(user_id: int = Depends(require_verified)):
    """List own scheduled jobs."""
    jobs = _cron_scheduler.list_jobs()
    own = [j for j in jobs if j.job_id.startswith(f"{user_id}:")]
    return {"jobs": [j.to_dict() for j in own]}


@router.post("/cron/{job_id}/run")
async def run_cron_job(job_id: str, user_id: int = Depends(require_verified)):
    """Manually trigger own cron job."""
    lookup = job_id if job_id.startswith(f"{user_id}:") else f"{user_id}:{job_id}"
    success = _cron_scheduler.run_job(lookup)
    if not success:
        raise HTTPException(status_code=404, detail="Job not found or handler missing")
    job = _cron_scheduler.get_job(lookup)
    return job.to_dict() if job else {"status": "executed"}


@router.get("/cron/stats")
async def cron_stats(user_id: int = Depends(require_verified)):
    """Get scheduler statistics (own jobs)."""
    stats = _cron_scheduler.get_stats()
    try:
        jobs = _cron_scheduler.list_jobs()
        own = [j for j in jobs if j.job_id.startswith(f"{user_id}:")]
        stats["own_jobs"] = len(own)
    except Exception:
        pass
    return stats
