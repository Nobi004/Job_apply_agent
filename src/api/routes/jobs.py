"""Job routes."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...db import init_models
from ...repositories.job_repo import JobRepository
from ..deps import get_db, get_current_user_id
from ..schemas.job import JobResponse, JobListResponse

router = APIRouter(prefix="/jobs", tags=["jobs"])


def get_repo(db: Session = Depends(get_db)) -> JobRepository:
    init_models()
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
    items = [JobResponse(**repo.to_dict(j, user_id=user_id)) for j in jobs]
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
    user_id: int = Depends(get_current_user_id),
    repo: JobRepository = Depends(get_repo),
):
    """Get jobs filtered by source."""
    jobs = repo.get_by_source(source)
    return [JobResponse(**repo.to_dict(j, user_id=user_id)) for j in jobs]
