"""Job repository — replaces legacy tracker/database.py raw SQL."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ..models.job import Job, Company


class JobRepository:
    """CRUD operations for Job model using SQLAlchemy."""

    def __init__(self, session: Session):
        self.session = session

    def save(self, job_data: Dict[str, Any]) -> Optional[int]:
        """Save a job from pipeline dict. Returns job ID or None if duplicate.

        Replaces legacy save_job().
        """
        url = job_data.get("url", "")
        if not url:
            return None

        existing = self.get_by_url(url)
        if existing:
            return existing.id

        tags = job_data.get("tags", [])
        if isinstance(tags, list):
            tags = ",".join(tags)

        job = Job(
            title=job_data.get("title", ""),
            company_name=job_data.get("company", ""),
            location=job_data.get("location", ""),
            url=url,
            source=job_data.get("source", ""),
            description=job_data.get("description", ""),
            salary_min=job_data.get("salary_min"),
            salary_max=job_data.get("salary_max"),
            remote=job_data.get("remote", True),
            tags=tags,
            total_score=job_data.get("match_score", 0),
            applied=job_data.get("applied", False),
        )

        # Set fit score breakdown if available
        fit = job_data.get("fit_breakdown", {})
        if fit:
            job.role_fit = fit.get("role_fit", 0)
            job.skill_fit = fit.get("skill_fit", 0)
            job.experience_fit = fit.get("experience_fit", 0)
            job.seniority_fit = fit.get("seniority_fit", 0)
            job.location_fit = fit.get("location_fit", 0)
            job.compensation_fit = fit.get("compensation_fit", 0)
            job.domain_fit = fit.get("domain_fit", 0)
            job.company_fit = fit.get("company_fit", 0)
            job.sponsorship_fit = fit.get("sponsorship_fit", 0)
            job.career_growth = fit.get("career_growth", 0)

        self.session.add(job)
        self.session.flush()
        return job.id

    def get_by_url(self, url: str) -> Optional[Job]:
        """Get job by URL."""
        result = self.session.execute(
            select(Job).where(Job.url == url)
        )
        return result.scalar_one_or_none()

    def get_by_id(self, job_id: int) -> Optional[Job]:
        """Get job by ID."""
        return self.session.get(Job, job_id)

    def get_all(self) -> List[Job]:
        """Get all jobs ordered by creation date."""
        result = self.session.execute(
            select(Job).order_by(Job.created_at.desc())
        )
        return list(result.scalars().all())

    def get_pending(self, min_score: float = 50) -> List[Job]:
        """Get pending (not applied) jobs with score >= min_score."""
        result = self.session.execute(
            select(Job)
            .where(Job.applied == False)
            .where(Job.total_score >= min_score)
            .order_by(Job.total_score.desc())
        )
        return list(result.scalars().all())

    def get_applied_urls(self) -> set:
        """Get all applied job URLs. Replaces legacy get_applied_urls()."""
        result = self.session.execute(
            select(Job.url).where(Job.applied == True)
        )
        return {row[0] for row in result.all()}

    def mark_applied(
        self,
        job_id: int,
        resume_path: str = "",
        cover_letter_path: str = "",
    ) -> None:
        """Mark a job as applied. Replaces legacy mark_applied()."""
        job = self.get_by_id(job_id)
        if job:
            job.applied = True
            job.applied_at = datetime.utcnow()
            self.session.flush()

    def get_stats(self) -> Dict[str, int]:
        """Get job statistics. Replaces legacy get_stats()."""
        total = self.session.execute(select(func.count(Job.id))).scalar() or 0
        matched = self.session.execute(
            select(func.count(Job.id)).where(Job.total_score >= 50)
        ).scalar() or 0
        applied = self.session.execute(
            select(func.count(Job.id)).where(Job.applied == True)
        ).scalar() or 0
        return {
            "total_jobs": total,
            "matched": matched,
            "applied": applied,
            "pending": total - applied,
        }

    def to_dict(self, job: Job) -> Dict[str, Any]:
        """Convert Job model to pipeline-compatible dict."""
        return {
            "id": job.id,
            "title": job.title,
            "company": job.company_name,
            "location": job.location,
            "url": job.url,
            "source": job.source,
            "description": job.description or "",
            "salary": f"{job.salary_min}-{job.salary_max}" if job.salary_min else "",
            "remote": job.remote,
            "tags": job.tags.split(",") if job.tags else [],
            "match_score": job.total_score,
            "applied": job.applied,
            "fit_breakdown": {
                "role_fit": job.role_fit,
                "skill_fit": job.skill_fit,
                "experience_fit": job.experience_fit,
                "seniority_fit": job.seniority_fit,
                "location_fit": job.location_fit,
                "compensation_fit": job.compensation_fit,
                "domain_fit": job.domain_fit,
                "company_fit": job.company_fit,
                "sponsorship_fit": job.sponsorship_fit,
                "career_growth": job.career_growth,
            },
        }
