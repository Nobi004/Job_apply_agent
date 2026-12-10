"""Job routes."""

import os

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...repositories.job_repo import JobRepository
from ..deps import get_current_user_id, get_db
from ..schemas.job import JobListResponse, JobResponse

router = APIRouter(prefix="/jobs", tags=["jobs"])


def get_repo(db: Session = Depends(get_db)) -> JobRepository:
    return JobRepository(db)


@router.get("", response_model=JobListResponse)
def list_jobs(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user_id: int = Depends(get_current_user_id),
    repo: JobRepository = Depends(get_repo),
):
    """List all jobs with pagination. Annotates with user's applied status."""
    if os.getenv('FREE_DEMO') == 'true':
        from ...models.job import Job
        from ...models.user import User
        from ...models.user_job_state import UserJobState
        user = repo.session.get(User, user_id)
        query = repo.session.query(Job)
        if user.email != 'demo@example.com':
            query = query.join(UserJobState).filter(UserJobState.user_id == user_id, UserJobState.ignored.is_(False), Job.source != 'demo')
        total = query.count()
        jobs = query.order_by(Job.created_at.desc()).offset((page - 1) * limit).limit(limit).all()
    else:
        total = repo.count_all()
        jobs = repo.get_all(page=page, limit=limit)
    items = [JobResponse(**d) for d in repo.to_dicts(jobs, user_id=user_id)]
    if os.getenv('FREE_DEMO') == 'true':
        from ..free_features import FreeJobScore
        scores = {row.job_id: row.score for row in repo.session.query(FreeJobScore).filter_by(user_id=user_id).all()}
        for item in items:
            if item.id in scores:
                item.total_score = scores[item.id]
    return JobListResponse(items=items, total=total, page=page, limit=limit)


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: int,
    user_id: int = Depends(get_current_user_id),
    repo: JobRepository = Depends(get_repo),
):
    """Get job by ID."""
    job = repo.get_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    result = JobResponse(**repo.to_dict(job, user_id=user_id))
    if os.getenv('FREE_DEMO') == 'true':
        from ..free_features import FreeJobScore
        score = repo.session.get(FreeJobScore, (user_id, job_id))
        if score:
            result.total_score = score.score
    return result


@router.get("/source/{source}")
def get_jobs_by_source(
    source: str,
    limit: int = Query(100, ge=1, le=200),
    user_id: int = Depends(get_current_user_id),
    repo: JobRepository = Depends(get_repo),
):
    """Get jobs filtered by source (capped, batch applied-status)."""
    jobs = repo.get_by_source(source, limit=limit)
    return [JobResponse(**d) for d in repo.to_dicts(jobs, user_id=user_id)]
