"""Search routes — manual search trigger, search run history, job actions, and metrics."""

import os
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ...models.job import Job
from ...models.search_preferences import SearchPreferences
from ...models.search_run import SearchRun
from ...models.user_job_state import UserJobState
from ..deps import get_current_user_id, get_db
from ..schemas.profile import SearchSettingsResponse

router = APIRouter(prefix="/search", tags=["search"])


# ── Schemas ────────────────────────────────────────────────────────────


class SearchRunResponse(BaseModel):
    """Response for a search run."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    status: str
    sources_attempted: int = 0
    sources_succeeded: int = 0
    jobs_discovered: int = 0
    jobs_after_dedup: int = 0
    jobs_after_history_filter: int = 0
    jobs_matched: int = 0
    jobs_notified: int = 0
    error_message: Optional[str] = None
    duration_ms: Optional[int] = None


class SearchNowResponse(BaseModel):
    """Response for manual search trigger."""

    status: str
    search_run_id: int
    jobs_found: int
    message: str


class JobActionResponse(BaseModel):
    """Response for job action (save/ignore/open)."""

    status: str
    job_id: int
    action: str
    message: str


class JobListItem(BaseModel):
    """Job item in history/saved lists."""

    id: int
    title: str
    company: Optional[str] = None
    location: Optional[str] = None
    url: Optional[str] = None
    match_score: Optional[float] = None
    saved: bool = False
    ignored: bool = False
    opened: bool = False
    first_seen_at: Optional[str] = None
    last_seen_at: Optional[str] = None


class SearchMetricsResponse(BaseModel):
    """Aggregate search metrics."""

    total_runs: int = 0
    completed_runs: int = 0
    failed_runs: int = 0
    total_jobs_discovered: int = 0
    total_jobs_matched: int = 0
    avg_duration_ms: Optional[float] = None
    avg_match_score: Optional[float] = None
    success_rate: Optional[float] = None
    source_health: Optional[dict] = None


class SchedulerHealthResponse(BaseModel):
    """Scheduler health status."""

    status: str
    total_users: int = 0
    due_users: int = 0
    last_check: Optional[str] = None


# ── Routes ─────────────────────────────────────────────────────────────


@router.post("/now", response_model=SearchNowResponse)
async def search_now(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Trigger an immediate personalized search for the current user."""
    from ...search.service import PersonalizedSearchService

    service = PersonalizedSearchService(db)
    search_run = await service.run_for_user(user_id)
    db.commit()

    return SearchNowResponse(
        status=search_run.status,
        search_run_id=search_run.id,
        jobs_found=search_run.jobs_matched,
        message=(
            f"Search completed: {search_run.jobs_matched} jobs matched"
            if search_run.status == "completed"
            else f"Search {search_run.status}: {search_run.error_message}"
        ),
    )


@router.get("/runs", response_model=List[SearchRunResponse])
def list_search_runs(
    limit: int = 20,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """List recent search runs for the current user."""
    runs = (
        db.query(SearchRun)
        .filter(SearchRun.user_id == user_id)
        .order_by(SearchRun.started_at.desc())
        .limit(limit)
        .all()
    )
    return [SearchRunResponse.model_validate(r.__dict__) for r in runs]


@router.get("/runs/{run_id}", response_model=SearchRunResponse)
def get_search_run(
    run_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get detailed information about a specific search run."""
    run = db.query(SearchRun).filter_by(id=run_id, user_id=user_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Search run not found")
    return SearchRunResponse.model_validate(run.__dict__)


@router.get("/schedule", response_model=SearchSettingsResponse)
def get_search_schedule(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get the current user's search schedule."""
    prefs = db.query(SearchPreferences).filter_by(user_id=user_id).first()
    if not prefs:
        raise HTTPException(status_code=404, detail="Search preferences not found")
    return SearchSettingsResponse.model_validate(prefs.__dict__)


# ── Job Actions ────────────────────────────────────────────────────────


def _upsert_job_state(db: Session, user_id: int, job_id: int, **kwargs) -> UserJobState:
    """Get or create UserJobState and apply updates."""
    state = db.query(UserJobState).filter_by(user_id=user_id, job_id=job_id).first()
    if not state:
        state = UserJobState(
            user_id=user_id,
            job_id=job_id,
            first_seen_at=datetime.now(timezone.utc),
            last_seen_at=datetime.now(timezone.utc),
            times_seen=1,
        )
        db.add(state)

    for key, value in kwargs.items():
        setattr(state, key, value)
    state.last_seen_at = datetime.now(timezone.utc)
    db.flush()
    return state


@router.post("/jobs/{job_id}/save", response_model=JobActionResponse)
def save_job(
    job_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Mark a job as saved."""
    job = db.query(Job).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    _state = _upsert_job_state(db, user_id, job_id, saved=True, ignored=False)
    db.commit()

    return JobActionResponse(
        status="saved",
        job_id=job_id,
        action="save",
        message=f"Job '{job.title}' saved successfully",
    )


@router.post("/jobs/{job_id}/ignore", response_model=JobActionResponse)
def ignore_job(
    job_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Mark a job as ignored (won't show in future digests)."""
    job = db.query(Job).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    _state = _upsert_job_state(db, user_id, job_id, ignored=True, saved=False)
    db.commit()

    return JobActionResponse(
        status="ignored",
        job_id=job_id,
        action="ignore",
        message=f"Job '{job.title}' ignored",
    )


@router.post("/jobs/{job_id}/unsave", response_model=JobActionResponse)
def unsave_job(
    job_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Remove an owned bookmark without hiding the listing from discovery."""
    state = db.query(UserJobState).filter_by(user_id=user_id, job_id=job_id).first()
    if not state:
        raise HTTPException(status_code=404, detail="Saved job not found")
    state.saved = False
    db.commit()
    return JobActionResponse(status="unsaved", job_id=job_id, action="unsave", message="Bookmark removed")


@router.post("/jobs/{job_id}/open", response_model=JobActionResponse)
def open_job(
    job_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Mark a job as opened/viewed."""
    job = db.query(Job).filter_by(id=job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    _state = _upsert_job_state(db, user_id, job_id, opened=True)
    db.commit()

    return JobActionResponse(
        status="opened",
        job_id=job_id,
        action="open",
        message=f"Job '{job.title}' marked as viewed",
    )


@router.get("/jobs/saved", response_model=List[JobListItem])
def list_saved_jobs(
    limit: int = 50,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """List all saved jobs for the current user."""
    states = (
        db.query(UserJobState)
        .filter(UserJobState.user_id == user_id, UserJobState.saved == True)  # noqa: E712
        .order_by(UserJobState.last_seen_at.desc())
        .limit(limit)
        .all()
    )

    result = []
    for state in states:
        job = db.query(Job).filter_by(id=state.job_id).first()
        if job:
            match_score = getattr(state, 'match_score', None)
            if os.getenv('FREE_DEMO') == 'true':
                from ..free_features import FreeJobScore
                score = db.get(FreeJobScore, (user_id, job.id))
                match_score = score.score if score else None
            result.append(
                JobListItem(
                    id=job.id,
                    title=job.title,
                    company=job.company_name,
                    location=job.location,
                    url=job.url,
                    match_score=match_score,
                    saved=state.saved,
                    ignored=state.ignored,
                    opened=state.opened,
                    first_seen_at=state.first_seen_at.isoformat() if state.first_seen_at else None,
                    last_seen_at=state.last_seen_at.isoformat() if state.last_seen_at else None,
                )
            )
    return result


@router.get("/history", response_model=List[JobListItem])
def list_job_history(
    limit: int = 50,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """List all previously seen jobs for the current user."""
    states = (
        db.query(UserJobState)
        .filter(UserJobState.user_id == user_id)
        .order_by(UserJobState.last_seen_at.desc())
        .limit(limit)
        .all()
    )

    result = []
    for state in states:
        job = db.query(Job).filter_by(id=state.job_id).first()
        if job:
            result.append(
                JobListItem(
                    id=job.id,
                    title=job.title,
                    company=job.company_name,
                    location=job.location,
                    url=job.url,
                    match_score=getattr(state, "match_score", None),
                    saved=state.saved,
                    ignored=state.ignored,
                    opened=state.opened,
                    first_seen_at=state.first_seen_at.isoformat() if state.first_seen_at else None,
                    last_seen_at=state.last_seen_at.isoformat() if state.last_seen_at else None,
                )
            )
    return result


# ── Metrics ────────────────────────────────────────────────────────────


@router.get("/metrics", response_model=SearchMetricsResponse)
def get_search_metrics(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get aggregate search metrics for the current user."""

    runs = db.query(SearchRun).filter_by(user_id=user_id).all()

    total_runs = len(runs)
    completed_runs = sum(1 for r in runs if r.status == "completed")
    failed_runs = sum(1 for r in runs if r.status == "failed")
    total_discovered = sum(r.jobs_discovered for r in runs)
    total_matched = sum(r.jobs_matched for r in runs)

    durations = [r.duration_ms for r in runs if r.duration_ms]
    avg_duration = sum(durations) / len(durations) if durations else None

    success_rate = (completed_runs / total_runs * 100) if total_runs > 0 else None

    # Compute source health from recent runs
    source_health = {}
    for r in runs[-10:]:  # Last 10 runs
        if r.sources_attempted > 0:
            attempted = r.sources_attempted
            succeeded = r.sources_succeeded
            _rate = (succeeded / attempted * 100) if attempted > 0 else 0
            if "overall" not in source_health:
                source_health["overall"] = {"attempted": 0, "succeeded": 0, "rate_pct": 0}
            source_health["overall"]["attempted"] += attempted
            source_health["overall"]["succeeded"] += succeeded
    if "overall" in source_health and source_health["overall"]["attempted"] > 0:
        source_health["overall"]["rate_pct"] = round(
            source_health["overall"]["succeeded"] / source_health["overall"]["attempted"] * 100, 1
        )

    return SearchMetricsResponse(
        total_runs=total_runs,
        completed_runs=completed_runs,
        failed_runs=failed_runs,
        total_jobs_discovered=total_discovered,
        total_jobs_matched=total_matched,
        avg_duration_ms=avg_duration,
        success_rate=round(success_rate, 1) if success_rate else None,
        source_health=source_health or None,
    )


# ── Scheduler ──────────────────────────────────────────────────────────


@router.get("/scheduler/health", response_model=SchedulerHealthResponse)
def scheduler_health(
    db: Session = Depends(get_db),
):
    """Get scheduler health and status."""

    from ...search.service import PersonalizedSearchService

    service = PersonalizedSearchService(db)

    all_prefs = db.query(SearchPreferences).filter(SearchPreferences.frequency.in_(["daily", "every_2_days"])).all()

    due_users = service.get_due_users()

    return SchedulerHealthResponse(
        status="running",
        total_users=len(all_prefs),
        due_users=len(due_users),
        last_check=datetime.now(timezone.utc).isoformat(),
    )
