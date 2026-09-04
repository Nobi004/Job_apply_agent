"""Application routes."""
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ...db import init_models
from ...repositories.application_repo import ApplicationRepository
from ...repositories.job_repo import JobRepository
from ...models.application import ApplicationStatus
from ..deps import get_db, get_current_user_id
from ..schemas.application import (
    ApplicationResponse,
    ApplicationCreate,
    StatusUpdate,
    EventResponse,
    DocumentResponse,
)

router = APIRouter(prefix="/applications", tags=["applications"])


def get_repo(db: Session = Depends(get_db)) -> ApplicationRepository:
    init_models()
    return ApplicationRepository(db)


def _app_response(app) -> ApplicationResponse:
    return ApplicationResponse(
        id=app.id,
        job_id=app.job_id,
        status=app.status.value if hasattr(app.status, "value") else app.status,
        resume_path=app.resume_path,
        cover_letter_path=app.cover_letter_path,
        quality_score=app.quality_score,
        notes=app.notes,
        applied_at=app.applied_at,
        response_at=app.response_at,
        interview_at=app.interview_at,
        offer_at=app.offer_at,
        created_at=app.created_at,
        updated_at=app.updated_at,
        job_title=app.job.title if app.job else None,
        company_name=app.job.company_name if app.job else None,
    )


@router.get("", response_model=List[ApplicationResponse])
def list_applications(
    status: Optional[str] = None,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """List current user's applications with optional status filter."""
    if status:
        try:
            status_enum = ApplicationStatus(status)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}")
        apps = repo.get_by_status(status_enum, user_id=user_id)
    else:
        apps = repo.get_all(user_id=user_id)
    return [_app_response(app) for app in apps]


@router.post("", response_model=ApplicationResponse, status_code=201)
def create_application(
    data: ApplicationCreate,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Create a new application for the current user."""
    existing = repo.get_by_job_id(data.job_id, user_id=user_id)
    if existing:
        raise HTTPException(status_code=409, detail="Application already exists for this job")

    job_repo = JobRepository(repo.session)
    job = job_repo.get_by_id(data.job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    app = repo.create(job_id=data.job_id, user_id=user_id, notes=data.notes or "")
    return _app_response(app)


@router.get("/{app_id}", response_model=ApplicationResponse)
def get_application(
    app_id: int,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Get application by ID (must belong to current user)."""
    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return _app_response(app)


@router.patch("/{app_id}/status", response_model=ApplicationResponse)
def update_status(
    app_id: int,
    data: StatusUpdate,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Update application status (must belong to current user)."""
    try:
        new_status = ApplicationStatus(data.status)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status: {data.status}")

    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    try:
        app = repo.transition(app_id, new_status, data.trigger, data.details or "")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if not app:
        raise HTTPException(status_code=404, detail="Application not found after transition")
    return _app_response(app)


@router.get("/{app_id}/events", response_model=list[EventResponse])
def get_events(
    app_id: int,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Get audit trail for an application."""
    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    events = repo.get_events(app_id)
    return [EventResponse.model_validate(e.__dict__) for e in events]


@router.get("/{app_id}/documents", response_model=List[DocumentResponse])
def get_documents(
    app_id: int,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Get all documents for an application."""
    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    docs = repo.get_documents(app_id)
    return [DocumentResponse.model_validate(d.__dict__) for d in docs]


@router.post("/{app_id}/documents", response_model=DocumentResponse, status_code=201)
def add_document(
    app_id: int,
    doc_type: str,
    file_path: str,
    quality_score: int = 0,
    truth_level: str = "GENERATED",
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Add a document to an application."""
    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    doc = repo.add_document(app_id, doc_type, file_path, quality_score, truth_level)
    repo.session.commit()
    return DocumentResponse.model_validate(doc.__dict__)


@router.post("/{app_id}/approve", response_model=ApplicationResponse)
def approve_application(
    app_id: int,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Approve an application package (WAITING_FOR_REVIEW → APPROVED)."""
    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    try:
        app = repo.transition(
            app_id,
            ApplicationStatus.APPROVED,
            trigger="user_action",
            details="User approved application package",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    repo.session.commit()
    return _app_response(app)


@router.post("/{app_id}/submit", response_model=ApplicationResponse)
def submit_application(
    app_id: int,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Submit an application (APPROVED → SUBMITTED)."""
    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    try:
        app = repo.transition(
            app_id,
            ApplicationStatus.SUBMITTED,
            trigger="user_action",
            details="Application submitted",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    repo.session.commit()
    return _app_response(app)


@router.post("/{app_id}/reject", response_model=ApplicationResponse)
def reject_application(
    app_id: int,
    reason: str = "",
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Reject/withdraw an application."""
    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    try:
        app = repo.transition(
            app_id,
            ApplicationStatus.REJECTED,
            trigger="user_action",
            details=reason or "Application rejected",
        )
    except ValueError:
        try:
            app = repo.transition(
                app_id,
                ApplicationStatus.WITHDRAWN,
                trigger="user_action",
                details=reason or "Application withdrawn",
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    repo.session.commit()
    return _app_response(app)


@router.get("/{app_id}/package")
def get_package(
    app_id: int,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Get full package data for an application."""
    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    documents = repo.get_documents(app_id)
    events = repo.get_events(app_id)

    return {
        "application_id": app.id,
        "job_id": app.job_id,
        "status": app.status.value if hasattr(app.status, "value") else app.status,
        "resume_path": app.resume_path,
        "cover_letter_path": app.cover_letter_path,
        "resume_version": app.resume_version,
        "quality_score": app.quality_score,
        "documents": [
            {
                "id": d.id,
                "doc_type": d.doc_type,
                "file_path": d.file_path,
                "quality_score": d.quality_score,
                "truth_level": d.truth_level,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in documents
        ],
        "events": [
            {
                "id": e.id,
                "from_status": e.from_status,
                "to_status": e.to_status,
                "trigger": e.trigger,
                "details": e.details,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ],
    }


class OutcomeCreate(BaseModel):
    final_status: str = ""
    response_time_days: Optional[int] = None
    interview_count: int = 0
    offer_salary: Optional[float] = None
    rejection_reason: str = ""
    lessons_learned: str = ""


@router.post("/{app_id}/outcome", status_code=201)
def record_outcome(
    app_id: int,
    data: OutcomeCreate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Record the outcome of an application."""
    from ...repositories.outcome_repo import OutcomeRepository

    app_repo = ApplicationRepository(db)
    app = app_repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    outcome_repo = OutcomeRepository(db)
    existing = outcome_repo.get_by_application_id(app_id, user_id=user_id)
    if existing:
        raise HTTPException(status_code=409, detail="Outcome already recorded for this application")

    outcome = outcome_repo.create(
        application_id=app_id,
        user_id=user_id,
        final_status=data.final_status,
        response_time_days=data.response_time_days,
        interview_count=data.interview_count,
        offer_salary=data.offer_salary,
        rejection_reason=data.rejection_reason,
        lessons_learned=data.lessons_learned,
    )
    db.commit()
    return outcome.to_dict()


@router.get("/analytics/outcomes")
def outcome_analytics(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get outcome analytics for current user."""
    from ...repositories.outcome_repo import OutcomeRepository
    outcome_repo = OutcomeRepository(db)
    return outcome_repo.get_analytics(user_id=user_id)
