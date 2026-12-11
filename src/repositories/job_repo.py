"""Job repository — replaces legacy tracker/database.py raw SQL."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models.application import Application, ApplicationStatus, ApplicationTrigger
from ..models.job import Job


class JobRepository:
    """CRUD operations for Job model using SQLAlchemy."""

    def __init__(self, session: Session):
        self.session = session

    def save(self, job_data: Dict[str, Any]) -> Optional[int]:
        """Save a job from pipeline dict. Returns job ID or None if duplicate.

        Idempotent on url unique constraint: handles race where concurrent insert
        raises IntegrityError by rolling back and returning existing.id.
        """
        url = job_data.get("url", "")
        if not url:
            return None

        existing = self.get_by_url(url)
        if existing:
            # Rows saved before fit breakdowns existed have skill_fit 0; fill them in.
            fit = job_data.get("fit_breakdown", {})
            if fit and not existing.skill_fit:
                for field in ("role_fit", "skill_fit", "experience_fit", "seniority_fit", "location_fit",
                              "compensation_fit", "domain_fit", "company_fit", "sponsorship_fit", "career_growth"):
                    if field in fit:
                        setattr(existing, field, fit[field])
                self.session.commit()
            return existing.id  # type: ignore[return-value]

        tags = job_data.get("tags", [])
        if isinstance(tags, list):
            tags = ",".join(tags)

        # Support both 'company' (legacy pipeline) and 'company_name' (model field) keys
        company_name = job_data.get("company_name") or job_data.get("company", "")

        job = Job(
            title=job_data.get("title", ""),
            company_name=company_name,
            location=job_data.get("location", ""),
            url=url,
            source=job_data.get("source", ""),
            description=job_data.get("description", ""),
            salary_min=job_data.get("salary_min"),
            salary_max=job_data.get("salary_max"),
            remote=job_data.get("remote", True),
            tags=tags,
            total_score=job_data.get("match_score", 0),
        )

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

        try:
            self.session.add(job)
            self.session.flush()
            return job.id  # type: ignore[return-value]
        except IntegrityError:
            self.session.rollback()
            existing = self.session.query(Job).filter_by(url=job_data["url"]).first()
            return existing.id if existing else None  # type: ignore[return-value]

    def get_by_url(self, url: str) -> Optional[Job]:
        """Get job by URL."""
        result = self.session.execute(select(Job).where(Job.url == url))
        return result.scalar_one_or_none()

    def get_by_id(self, job_id: int) -> Optional[Job]:
        """Get job by ID."""
        return self.session.get(Job, job_id)

    def get_all(self, page: int = 1, limit: int = 20) -> List[Job]:
        """Get all jobs ordered by creation date (paginated)."""
        offset = (page - 1) * limit
        result = self.session.execute(select(Job).order_by(Job.created_at.desc()).offset(offset).limit(limit))
        return list(result.scalars().all())

    def count_all(self) -> int:
        """Count total jobs."""
        return self.session.execute(select(func.count(Job.id))).scalar() or 0

    def has_user_applied(self, job_id: int, user_id: int) -> bool:
        """Check if a user has applied to a job."""
        result = self.session.execute(
            select(func.count(Application.id)).where(
                Application.job_id == job_id,
                Application.user_id == user_id,
            )
        )
        return (result.scalar() or 0) > 0

    def get_user_applied_job_ids(self, user_id: int) -> set:
        """Get all job IDs the user has applied to."""
        result = self.session.execute(select(Application.job_id).where(Application.user_id == user_id))
        return {row[0] for row in result.all()}

    def get_pending(self, min_score: float = 50, user_id: Optional[int] = None, limit: int = 200) -> List[Job]:
        """Get jobs with score >= min_score, optionally excluding those user applied to."""
        query = select(Job).where(Job.total_score >= min_score)
        if user_id is not None:
            # Chunk NOT IN to avoid unbounded IN clause on large histories.
            applied_ids = self.get_user_applied_job_ids(user_id)
            if applied_ids:
                ids = list(applied_ids)
                for i in range(0, len(ids), 500):
                    chunk = ids[i : i + 500]
                    query = query.where(Job.id.notin_(chunk))
        result = self.session.execute(query.order_by(Job.total_score.desc()).limit(limit))
        return list(result.scalars().all())

    def get_stats(self, user_id: Optional[int] = None) -> Dict[str, int]:
        """Get job statistics."""
        total = self.session.execute(select(func.count(Job.id))).scalar() or 0
        matched = self.session.execute(select(func.count(Job.id)).where(Job.total_score >= 50)).scalar() or 0
        applied = 0
        if user_id is not None:
            applied = (
                self.session.execute(select(func.count(Application.id)).where(Application.user_id == user_id)).scalar()
                or 0
            )
        return {
            "total_jobs": total,
            "matched": matched,
            "applied": applied,
            "pending": total - applied,
        }

    def get_by_source(self, source: str, limit: int = 100) -> List[Job]:
        """Get jobs from a specific source (capped)."""
        result = self.session.execute(
            select(Job).where(Job.source == source).order_by(Job.created_at.desc()).limit(limit)
        )
        return list(result.scalars().all())

    def mark_applied(self, job_id: int, user_id: int) -> None:
        """Mark a job as applied by creating or updating an Application record (user-scoped)."""
        existing = self.session.execute(
            select(Application).where(
                Application.job_id == job_id,
                Application.user_id == user_id,
            )
        ).scalar_one_or_none()

        if existing:
            if existing.status != ApplicationStatus.APPLIED:
                existing.transition(
                    ApplicationStatus.APPLIED,
                    ApplicationTrigger.USER_ACTION,
                    details="Marked as applied via bot command",
                )
                existing.applied_at = datetime.now(timezone.utc)  # type: ignore[assignment]
        else:
            app = Application(
                job_id=job_id,
                user_id=user_id,
                status=ApplicationStatus.APPLIED,
                applied_at=datetime.now(timezone.utc),
            )
            self.session.add(app)

    def to_dicts(self, jobs: List[Job], user_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Batch-convert jobs (single applied-ids query — avoids N+1)."""
        applied_ids: Optional[set] = None
        if user_id is not None:
            applied_ids = self.get_user_applied_job_ids(user_id)
        return [self.to_dict(j, user_id=user_id, _applied_ids=applied_ids) for j in jobs]

    def to_dict(self, job: Job, user_id: Optional[int] = None, _applied_ids: Optional[set] = None) -> Dict[str, Any]:
        """Convert Job model to dict. Annotates with applied status if user_id provided."""
        applied = False
        if user_id is not None:
            if _applied_ids is not None:
                applied = job.id in _applied_ids
            else:
                applied = self.has_user_applied(job.id, user_id)  # type: ignore[arg-type]
        return {
            "id": job.id,
            "title": job.title,
            "company_name": job.company_name,
            "location": job.location,
            "url": job.url,
            "source": job.source,
            "description": job.description or "",
            "remote": job.remote,
            "tags": job.tags,
            "total_score": job.total_score,
            "applied": applied,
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
            "interview_probability": None,
            "created_at": job.created_at.isoformat() if job.created_at else None,
        }
