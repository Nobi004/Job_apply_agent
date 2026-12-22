"""Application routes."""

import logging
import os
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ...models.application import ApplicationStatus
from ...models.candidate import CandidateProfile
from ...repositories.application_repo import ApplicationRepository
from ...repositories.job_repo import JobRepository
from ..deps import get_current_user_id, get_db
from ..schemas.application import (
    ApplicationCreate,
    ApplicationResponse,
    DocumentResponse,
    EventResponse,
    StatusUpdate,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/applications", tags=["applications"])


def get_repo(db: Session = Depends(get_db)) -> ApplicationRepository:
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
        source_resume_id=app.source_resume_id,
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
    from ...models.resume import Resume

    existing = repo.get_by_job_id(data.job_id, user_id=user_id)
    if existing:
        raise HTTPException(status_code=409, detail="Application already exists for this job")

    job_repo = JobRepository(repo.session)
    job = job_repo.get_by_id(data.job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    source_resume_id = None
    if data.resume_id is not None:
        resume = repo.session.query(Resume).filter(Resume.id == data.resume_id, Resume.user_id == user_id).first()
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found")
        source_resume_id = resume.id

    app = repo.create(job_id=data.job_id, user_id=user_id, notes=data.notes or "")
    if source_resume_id is not None:
        app.source_resume_id = source_resume_id  # type: ignore[assignment]
        repo.session.commit()
    return _app_response(app)


@router.get("/recommend-resume")
def recommend_resume(
    job_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Score each library resume against a job, return the winner."""
    from ...ai.features.ats_scanner import ATSScanner
    from ...models.job import Job
    from ...models.resume import Resume
    from ...resume.extraction import extract_text

    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job_text = f"{job.title}\n{job.company_name}\n{job.description or ''}"
    resumes = db.query(Resume).filter(Resume.user_id == user_id).all()
    if not resumes:
        raise HTTPException(status_code=404, detail="No resumes uploaded")
    scanner = ATSScanner()
    best_id, best_score = None, -1.0
    for resume in resumes:
        try:
            with open(resume.storage_path, "rb") as f:
                text = extract_text(str(resume.original_filename or "resume"), f.read())
        except OSError:
            continue
        score = float(scanner.scan(resume_text=text, job_description=job_text).to_dict().get("overall_score", 0))
        if score > best_score:
            best_id, best_score = resume.id, score
    return {"resume_id": best_id, "score": best_score}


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


def _is_own_document_path(file_path: str, user_id: int) -> bool:
    """True for the user's own R2 key, or a file in their folder under data/."""
    from ...config import get_data_dir
    from ...storage.base import validate_key

    try:
        if file_path.startswith("users/"):
            return validate_key(file_path).startswith(f"users/{user_id}/")
        parts = Path(file_path).resolve().relative_to(get_data_dir().resolve()).parts
    except (OSError, ValueError):
        return False
    return len(parts) > 2 and parts[0] in ("cover_letters", "resumes", "users") and parts[1] == str(user_id)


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
    if not _is_own_document_path(file_path, user_id):
        raise HTTPException(status_code=400, detail="Invalid document path")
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
    from ...admin.pauses import PauseActive, require_unpaused_strict

    try:
        require_unpaused_strict(repo.session, "submissions")
    except PauseActive as e:
        raise HTTPException(status_code=503, detail=str(e))
    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    from ...admin.quarantine import assert_not_quarantined

    assert_not_quarantined(repo.session, app_id)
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


# ── Document Generation ──────────────────────────────────────────────


@router.post("/{app_id}/generate-resume", response_model=ApplicationResponse)
def generate_resume(
    app_id: int,
    request: Request,
    resume_id: Optional[int] = None,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Generate a tailored resume for an application using the Node.js pipeline."""
    import uuid as _uuid

    from ...admin.pauses import PauseActive, require_unpaused_strict
    from ...config import get_settings
    from ...entitlements import guard, settle_failure, settle_success
    from ...models.resume import Resume

    if not get_settings().legacy_resume_generator_enabled:
        raise HTTPException(status_code=503, detail="CV builder is being rebuilt")

    try:
        require_unpaused_strict(repo.session, "generation")
    except PauseActive as e:
        raise HTTPException(status_code=503, detail=str(e))

    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    source_resume_id = app.source_resume_id
    if resume_id is not None:
        resume = repo.session.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user_id).first()
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found")
        source_resume_id = resume.id

    op_key = request.headers.get("Idempotency-Key") or f"gen:{app_id}:resume.generated:{_uuid.uuid4().hex[:12]}"
    guard(repo.session, user_id, "resume.generated", f"resume:{op_key}")

    job = app.job
    if not job:
        settle_failure(repo.session, f"resume:{op_key}")
        raise HTTPException(status_code=404, detail="Job not found for this application")

    # Build job dict for ResumeGenerator
    job_dict = {
        "title": job.title,
        "company": job.company_name or "Unknown",
        "location": job.location or "",
        "description": job.description or "",
        "url": job.url or "",
    }

    try:
        from ...apply.resume_generator import ResumeGenerator

        generator = ResumeGenerator()
        result = generator.generate(job_dict)

        pdf_path = result.get("pdf", "")
        if pdf_path and os.path.exists(pdf_path):
            app.resume_path = pdf_path  # type: ignore[assignment]
            repo.add_document(
                app_id,
                doc_type="resume",
                file_path=pdf_path,
                quality_score=0,
                truth_level="GENERATED",
                source_resume_id=source_resume_id,  # type: ignore[arg-type]
            )
            repo.session.commit()
            settle_success(repo.session, f"resume:{op_key}")
            return _app_response(app)
        else:
            settle_failure(repo.session, f"resume:{op_key}")
            raise HTTPException(status_code=500, detail="Resume generation failed — output file not found")

    except FileNotFoundError:
        settle_failure(repo.session, f"resume:{op_key}")
        raise HTTPException(
            status_code=503,
            detail="Resume generation unavailable — Node.js not found. Install Node.js to enable this feature.",
        )
    except Exception as e:
        logger.exception("Resume generation failed for application %d", app_id)
        try:
            settle_failure(repo.session, f"resume:{op_key}")
        except Exception:
            pass
        try:
            from ...monitoring.sentry_setup import capture_exception

            capture_exception(e, {"app_id": app_id, "user_id": user_id})
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Resume generation failed: {str(e)}")


@router.post("/{app_id}/generate-cover-letter", response_model=ApplicationResponse)
def generate_cover_letter(
    app_id: int,
    request: Request,
    engine: str = Query("template", description="Engine: 'template' or 'evidence'"),
    resume_id: Optional[int] = None,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Generate a tailored cover letter for an application.

    engine='template' uses the template-based CoverLetterGenerator.
    engine='evidence' uses the evidence-backed CoverLetterEvidenceEngine.
    """
    import uuid as _uuid

    from ...admin.pauses import PauseActive, require_unpaused_strict
    from ...entitlements import guard, settle_failure, settle_success
    from ...models.resume import Resume

    try:
        require_unpaused_strict(repo.session, "generation")
    except PauseActive as e:
        raise HTTPException(status_code=503, detail=str(e))

    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    source_resume_id = app.source_resume_id
    if resume_id is not None:
        resume = repo.session.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user_id).first()
        if resume is None:
            raise HTTPException(status_code=404, detail="Resume not found")
        source_resume_id = resume.id

    op_key = request.headers.get("Idempotency-Key") or f"gen:{app_id}:cover_letter.generated:{_uuid.uuid4().hex[:12]}"
    guard(repo.session, user_id, "cover_letter.generated", f"cover:{op_key}")

    job = app.job
    if not job:
        settle_failure(repo.session, f"cover:{op_key}")
        raise HTTPException(status_code=404, detail="Job not found for this application")

    job_dict = {
        "title": job.title,
        "company": job.company_name or "Unknown",
        "location": job.location or "",
        "description": job.description or "",
        "url": job.url or "",
    }

    try:
        if engine == "evidence":
            from ...apply.cover_letter_engine import CoverLetterEvidenceEngine
            from ...candidate.evidence_store import EvidenceStore

            profile = repo.session.query(CandidateProfile).filter_by(user_id=user_id).first()
            if not profile:
                raise HTTPException(status_code=400, detail="Candidate profile not found. Complete your profile first.")

            store = EvidenceStore(repo.session)
            engine_instance = CoverLetterEvidenceEngine(store, profile.email)  # type: ignore[arg-type]
            cover_letter_text = engine_instance.generate(job_dict)

            # Save to file
            output_dir = Path(__file__).parent.parent.parent.parent / "data" / "cover_letters" / str(user_id)
            output_dir.mkdir(parents=True, exist_ok=True)
            filepath = output_dir / f"{app_id}.txt"
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(cover_letter_text)

        else:
            from ...apply.cover_letter import CoverLetterGenerator

            generator = CoverLetterGenerator()
            filepath = generator.generate(job_dict, user_id=user_id, application_id=app_id)  # type: ignore[assignment]

        if filepath and os.path.exists(str(filepath)):
            app.cover_letter_path = str(filepath)  # type: ignore[assignment]
            repo.add_document(
                app_id,
                doc_type="cover_letter",
                file_path=str(filepath),
                quality_score=0,
                truth_level="GENERATED",
                source_resume_id=source_resume_id,  # type: ignore[arg-type]
            )
            repo.session.commit()
            settle_success(repo.session, f"cover:{op_key}")
            return _app_response(app)
        else:
            settle_failure(repo.session, f"cover:{op_key}")
            raise HTTPException(status_code=500, detail="Cover letter generation failed")

    except HTTPException:
        try:
            settle_failure(repo.session, f"cover:{op_key}")
        except Exception:
            pass
        raise
    except Exception as e:
        logger.exception("Cover letter generation failed for application %d", app_id)
        try:
            settle_failure(repo.session, f"cover:{op_key}")
        except Exception:
            pass
        try:
            from ...monitoring.sentry_setup import capture_exception

            capture_exception(e, {"app_id": app_id, "user_id": user_id, "engine": engine})
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Cover letter generation failed: {str(e)}")


@router.get("/{app_id}/download/{doc_type}")
def download_document(
    app_id: int,
    doc_type: str,
    user_id: int = Depends(get_current_user_id),
    repo: ApplicationRepository = Depends(get_repo),
):
    """Download a generated document (resume or cover_letter)."""
    if doc_type not in ("resume", "cover_letter"):
        raise HTTPException(status_code=400, detail="doc_type must be 'resume' or 'cover_letter'")

    app = repo.get_by_id(app_id, user_id=user_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    from ...admin.quarantine import assert_not_quarantined

    assert_not_quarantined(repo.session, app_id, doc_type)

    if doc_type == "resume":
        file_path = app.resume_path
    else:
        file_path = app.cover_letter_path

    if not file_path or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail=f"No {doc_type} document found. Generate it first.")

    # Determine media type
    if file_path.endswith(".pdf"):
        media_type = "application/pdf"
    elif file_path.endswith(".docx"):
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        media_type = "text/plain"

    filename = os.path.basename(file_path)
    return FileResponse(
        path=file_path,
        media_type=media_type,
        filename=filename,
    )
