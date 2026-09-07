"""Orchestration API Routes.

Pipeline management, event bus, and cron scheduler endpoints.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any, Callable, Dict, List, Optional

from src.orchestration import PipelineOrchestrator, CronScheduler
from src.events.triggers import event_bus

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
async def create_pipeline(request: PipelineCreateRequest):
    """Create a new pipeline run."""
    orchestrator = PipelineOrchestrator()
    run = orchestrator.create_run(
        stages=request.stages,
        context=request.context,
        pipeline_id=request.pipeline_id,
    )
    return run.to_dict()


@router.get("/pipeline/{pipeline_id}")
async def get_pipeline(pipeline_id: str):
    """Get pipeline status."""
    orchestrator = PipelineOrchestrator()
    run = orchestrator.get_run(pipeline_id)
    if not run:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return run.to_dict()


@router.post("/pipeline/{pipeline_id}/pause")
async def pause_pipeline(pipeline_id: str):
    """Pause a running pipeline."""
    orchestrator = PipelineOrchestrator()
    try:
        run = orchestrator.pause_run(pipeline_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return run.to_dict()


@router.post("/pipeline/{pipeline_id}/resume")
async def resume_pipeline(pipeline_id: str):
    """Resume a paused pipeline."""
    orchestrator = PipelineOrchestrator()
    try:
        run = orchestrator.resume_run(pipeline_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return run.to_dict()


# ── Event Endpoints ──

@router.post("/events/publish")
async def publish_event(event_type: str, data: Dict[str, Any] = {}):
    """Publish an event."""
    event_bus.emit(event_type, data, source="orchestration_api")
    return {"event_type": event_type, "status": "published"}


@router.get("/events/history")
async def get_event_history(event_type: Optional[str] = None, limit: int = 50):
    """Get event history from persistent store."""
    events = event_bus.get_history_from_db(event_name=event_type, limit=limit)
    return {"events": events, "total": len(events)}


# ── Cron Endpoints ──

@router.post("/cron/add")
async def add_cron_job(request: CronJobRequest):
    """Add a scheduled job."""
    job = _cron_scheduler.add_job(
        job_id=request.job_id,
        name=request.name,
        handler_name=request.handler_name,
        interval_seconds=request.interval_seconds,
        schedule=request.schedule,
    )
    return job.to_dict()


@router.get("/cron/jobs")
async def list_cron_jobs():
    """List all scheduled jobs."""
    jobs = _cron_scheduler.list_jobs()
    return {"jobs": [j.to_dict() for j in jobs]}


@router.post("/cron/{job_id}/run")
async def run_cron_job(job_id: str):
    """Manually trigger a cron job."""
    success = _cron_scheduler.run_job(job_id)
    if not success:
        raise HTTPException(status_code=404, detail="Job not found or handler missing")
    job = _cron_scheduler.get_job(job_id)
    return job.to_dict() if job else {"status": "executed"}


@router.get("/cron/stats")
async def cron_stats():
    """Get scheduler statistics."""
    return _cron_scheduler.get_stats()
