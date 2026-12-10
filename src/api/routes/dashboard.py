"""Dashboard analytics routes."""

import os

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ...models.application import Application, ApplicationStatus
from ...models.job import Job
from ...models.networking import Contact, FollowUpSchedule
from ..deps import get_current_user_id, get_db

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats")
def get_dashboard_stats(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get dashboard overview statistics for current user."""
    job_query = db.query(Job)
    if os.getenv('FREE_DEMO') == 'true':
        from ...models.user import User
        from ...models.user_job_state import UserJobState
        if db.get(User, user_id).email != 'demo@example.com':
            job_query = job_query.join(UserJobState).filter(UserJobState.user_id == user_id, Job.source != 'demo')
    total_jobs = job_query.count()
    total_applications = db.query(Application).filter(Application.user_id == user_id).count()
    total_contacts = db.query(Contact).filter(Contact.user_id == user_id).count()
    pending_followups = (
        db.query(FollowUpSchedule)
        .filter(
            FollowUpSchedule.user_id == user_id,
            FollowUpSchedule.status == "pending",
        )
        .count()
    )

    status_counts = {}
    for status in ApplicationStatus:
        count = (
            db.query(Application)
            .filter(
                Application.user_id == user_id,
                Application.status == status,
            )
            .count()
        )
        if count > 0:
            status_counts[status.value] = count

    source_counts = {}
    sources = job_query.with_entities(Job.source, func.count(Job.id)).group_by(Job.source).all()
    for source, count in sources:
        if source:
            source_counts[source] = count

    avg_score_result = job_query.with_entities(func.avg(Job.total_score)).scalar()
    if os.getenv('FREE_DEMO') == 'true':
        from ...models.user import User
        from ..free_features import FreeJobScore
        if db.get(User, user_id).email != 'demo@example.com':
            avg_score_result = db.query(func.avg(FreeJobScore.score)).filter_by(user_id=user_id).scalar()
    avg_score = round(float(avg_score_result or 0), 1)

    conversion_rate = round(total_applications / total_jobs * 100, 1) if total_jobs > 0 else 0

    return {
        "total_jobs": total_jobs,
        "total_applications": total_applications,
        "total_contacts": total_contacts,
        "pending_followups": pending_followups,
        "applications_by_status": status_counts,
        "jobs_by_source": source_counts,
        "average_match_score": avg_score,
        "conversion_rate_pct": conversion_rate,
    }


@router.get("/pipeline")
def get_pipeline_view(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get pipeline funnel view for current user."""
    stages = [
        ("discovered", ApplicationStatus.DISCOVERED),
        ("qualified", ApplicationStatus.QUALIFIED),
        ("prepared", ApplicationStatus.PREPARED),
        ("applied", ApplicationStatus.APPLIED),
        ("screening", ApplicationStatus.SCREENING),
        ("interview", ApplicationStatus.INTERVIEW),
        ("offer", ApplicationStatus.OFFER),
    ]

    funnel = []
    for label, status in stages:
        count = (
            db.query(Application)
            .filter(
                Application.user_id == user_id,
                Application.status == status,
            )
            .count()
        )
        funnel.append({"stage": label, "count": count})

    return {"funnel": funnel}


@router.get("/activity")
def get_recent_activity(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get recent activity feed for current user."""
    recent_apps = (
        db.query(Application)
        .filter(
            Application.user_id == user_id,
        )
        .order_by(Application.created_at.desc())
        .limit(10)
        .all()
    )

    activity = []
    for app in recent_apps:
        job = app.job
        activity.append(
            {
                "type": "application",
                "status": app.status.value if hasattr(app.status, "value") else app.status,
                "job_title": job.title if job else "Unknown",
                "company": job.company_name if job else "Unknown",
                "created_at": app.created_at.isoformat() if app.created_at else None,
            }
        )

    return {"activity": activity}
