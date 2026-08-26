"""Dashboard analytics routes."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ...db import init_models
from ...models.application import Application, ApplicationStatus
from ...models.job import Job
from ...models.networking import Contact, FollowUpSchedule
from ..deps import get_db

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    """Get dashboard overview statistics."""
    init_models()

    total_jobs = db.query(Job).count()
    total_applications = db.query(Application).count()
    total_contacts = db.query(Contact).count()
    pending_followups = db.query(FollowUpSchedule).filter(
        FollowUpSchedule.status == "pending"
    ).count()

    # Applications by status
    status_counts = {}
    for status in ApplicationStatus:
        count = db.query(Application).filter(Application.status == status).count()
        if count > 0:
            status_counts[status.value] = count

    # Jobs by source
    source_counts = {}
    from sqlalchemy import func
    sources = db.query(Job.source, func.count(Job.id)).group_by(Job.source).all()
    for source, count in sources:
        if source:
            source_counts[source] = count

    # Average match score
    avg_score_result = db.query(func.avg(Job.total_score)).scalar()
    avg_score = round(float(avg_score_result or 0), 1)

    # Conversion rate (applications / jobs)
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
def get_pipeline_view(db: Session = Depends(get_db)):
    """Get pipeline funnel view."""
    init_models()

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
        count = db.query(Application).filter(Application.status == status).count()
        funnel.append({"stage": label, "count": count})

    return {"funnel": funnel}


@router.get("/activity")
def get_recent_activity(db: Session = Depends(get_db)):
    """Get recent activity feed."""
    init_models()

    recent_apps = db.query(Application).order_by(
        Application.created_at.desc()
    ).limit(10).all()

    activity = []
    for app in recent_apps:
        job = app.job
        activity.append({
            "type": "application",
            "status": app.status.value if hasattr(app.status, "value") else app.status,
            "job_title": job.title if job else "Unknown",
            "company": job.company_name if job else "Unknown",
            "created_at": app.created_at.isoformat() if app.created_at else None,
        })

    return {"activity": activity}
