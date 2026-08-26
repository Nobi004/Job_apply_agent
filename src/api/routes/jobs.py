"""Job routes."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...db import init_models
from ...repositories.job_repo import JobRepository
from ..deps import get_db
from ..schemas.job import JobResponse, JobListResponse

router = APIRouter(prefix="/jobs", tags=["jobs"])


def get_repo(db: Session = Depends(get_db)) -> JobRepository:
    init_models()
    return JobRepository(db)


@router.get("", response_model=JobListResponse)
def list_jobs(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    repo: JobRepository = Depends(get_repo),
):
    """List all jobs with pagination."""
    offset = (page - 1) * limit
    all_jobs = repo.get_all()
    total = len(all_jobs)
    page_jobs = all_jobs[offset : offset + limit]
    return JobListResponse(
        items=[JobResponse.model_validate(j.__dict__) for j in page_jobs],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: int, repo: JobRepository = Depends(get_repo)):
    """Get job by ID."""
    job = repo.get_by_id(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobResponse.model_validate(job.__dict__)


@router.get("/source/{source}")
def get_jobs_by_source(
    source: str,
    repo: JobRepository = Depends(get_repo),
):
    """Get jobs filtered by source."""
    all_jobs = repo.get_all()
    filtered = [j for j in all_jobs if j.source == source]
    return [JobResponse.model_validate(j.__dict__) for j in filtered]
