"""Job routes."""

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
    total = repo.count_all()
    jobs = repo.get_all(page=page, limit=limit)
    items = [JobResponse(**d) for d in repo.to_dicts(jobs, user_id=user_id)]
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
    return JobResponse(**repo.to_dict(job, user_id=user_id))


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
