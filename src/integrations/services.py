"""Service layer for AI connector integrations.

Wraps existing business logic (search, ATS scan, applications, documents,
digests, outreach) behind scoped, user-owned service functions. Each function
takes a SQLAlchemy `Session` and a `user_id`, enforces ownership, and returns
a plain dict — no FastAPI dependencies, no HTTP concerns.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from ..ai.features.ats_scanner import ATSScanner
from ..models.application import ApplicationStatus
from ..models.candidate import CandidateProfile
from ..models.integration_command_log import IntegrationCommandLog
from ..models.networking import Contact, FollowUpSchedule
from ..models.resume import Resume
from ..models.search_preferences import SearchPreferences
from ..models.search_run import SearchRun
from ..models.user_job_state import UserJobState
from ..repositories.application_repo import ApplicationRepository
from ..repositories.job_repo import JobRepository


class IntegrationServiceError(Exception):
    """Raised when an integration service operation fails."""

    def __init__(self, error: str, description: str = "", status_code: int = 400):
        super().__init__(description or error)
        self.error = error
        self.description = description
        self.status_code = status_code


# ── Jobs / search ───────────────────────────────────────────────────────


async def svc_search_jobs(db: Session, *, user_id: int, query: str, limit: int = 10) -> dict:
    """Run a personalized search for the user and return matched jobs."""
    # Imported lazily: the search stack pulls in scraper dependencies
    # (bs4, etc.) that the read-only demo package intentionally omits.
    from ..search.service import PersonalizedSearchService

    service = PersonalizedSearchService(db)
    run = await service.run_for_user(user_id)
    db.commit()

    jobs = []
    for j in run.jobs_matched if hasattr(run, "jobs_matched") else []:
        jobs.append(
            {
                "id": getattr(j, "id", None),
                "title": getattr(j, "title", None),
                "company": getattr(j, "company_name", None),
                "location": getattr(j, "location", None),
                "url": getattr(j, "url", None),
                "match_score": getattr(j, "total_score", None),
            }
        )

    return {
        "search_run_id": run.id,
        "status": run.status,
        "jobs_found": run.jobs_matched,
        "jobs": jobs,
        "message": f"Search {run.status}: {run.jobs_matched} jobs matched",
    }


# ── ATS / resume ────────────────────────────────────────────────────────


def svc_scan_resume(
    db: Session,
    *,
    user_id: int,
    resume_text: str,
    job_description: str = "",
    candidate_skills: Optional[list[str]] = None,
) -> dict:
    """Scan resume text for ATS compatibility."""
    scanner = ATSScanner()
    result = scanner.scan(
        resume_text=resume_text,
        job_description=job_description,
        candidate_skills=candidate_skills,
    )
    return result.to_dict()


def svc_scan_library_resume(
    db: Session,
    *,
    user_id: int,
    resume_id: int,
    job_description: Optional[str] = None,
) -> dict:
    """Scan a library resume (stored file) for ATS compatibility."""
    resume = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user_id).first()
    if not resume:
        raise IntegrationServiceError("Resume not found", status_code=404)

    storage_path = str(resume.storage_path)
    if storage_path.startswith("users/"):
        from ..storage.factory import get_storage_backend

        raw = get_storage_backend().get(key=storage_path)
    else:
        from pathlib import Path

        raw = Path(storage_path).read_bytes()

    from ..resume.extraction import EmptyDocument, UnsupportedType, extract_text

    try:
        resume_text = extract_text(str(resume.original_filename or "resume"), raw)
    except (UnsupportedType, EmptyDocument) as e:
        raise IntegrationServiceError(str(e), status_code=400)

    profile = db.query(CandidateProfile).filter_by(user_id=user_id).first()
    skills = [s.name for s in profile.skills] if profile else []

    job_desc = job_description or ""
    scanner = ATSScanner()
    result = scanner.scan(
        resume_text=resume_text,
        job_description=job_desc,
        candidate_skills=skills,
    ).to_dict()

    resume.ats_last_score = result.get("overall_score")
    resume.ats_checked_at = datetime.utcnow()
    db.commit()

    return {
        "resume_id": resume.id,
        "score": result.get("overall_score", 0),
        "gaps": result.get("keyword_gaps", []),
        "suggestions": result.get("content_issues", []) + result.get("formatting_issues", []),
    }


# ── Applications ────────────────────────────────────────────────────────


def svc_get_applications(db: Session, *, user_id: int, status: Optional[str] = None) -> list[dict]:
    """List the user's applications, optionally filtered by status."""
    repo = ApplicationRepository(db)
    if status:
        try:
            status_enum = ApplicationStatus(status)
        except ValueError:
            raise IntegrationServiceError(f"Invalid status: {status}", status_code=400)
        apps = repo.get_by_status(status_enum, user_id=user_id)
    else:
        apps = repo.get_all(user_id=user_id)

    return [
        {
            "id": a.id,
            "job_id": a.job_id,
            "status": a.status.value if hasattr(a.status, "value") else a.status,
            "resume_path": a.resume_path,
            "cover_letter_path": a.cover_letter_path,
            "quality_score": a.quality_score,
            "notes": a.notes,
            "job_title": a.job.title if a.job else None,
            "company_name": a.job.company_name if a.job else None,
        }
        for a in apps
    ]


def svc_create_application(
    db: Session, *, user_id: int, job_id: int, notes: Optional[str] = None, resume_id: Optional[int] = None
) -> dict:
    """Create a new application for the user."""
    repo = ApplicationRepository(db)

    existing = repo.get_by_job_id(job_id, user_id=user_id)
    if existing:
        raise IntegrationServiceError("Application already exists for this job", status_code=409)

    job_repo = JobRepository(db)
    job = job_repo.get_by_id(job_id)
    if not job:
        raise IntegrationServiceError("Job not found", status_code=404)

    source_resume_id = None
    if resume_id is not None:
        resume = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user_id).first()
        if not resume:
            raise IntegrationServiceError("Resume not found", status_code=404)
        source_resume_id = resume.id

    app = repo.create(job_id=job_id, user_id=user_id, notes=notes or "")
    if source_resume_id is not None:
        app.source_resume_id = source_resume_id
        db.commit()

    return {
        "id": app.id,
        "job_id": app.job_id,
        "status": app.status.value if hasattr(app.status, "value") else app.status,
        "resume_path": app.resume_path,
        "company_name": job.company_name,
        "job_title": job.title,
    }


# ── Documents ───────────────────────────────────────────────────────────


def svc_generate_resume(db: Session, *, user_id: int, application_id: int, resume_id: Optional[int] = None) -> dict:
    """Generate a tailored resume for an application."""
    repo = ApplicationRepository(db)
    app = repo.get_by_id(application_id, user_id=user_id)
    if not app:
        raise IntegrationServiceError("Application not found", status_code=404)

    if resume_id is not None:
        resume = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user_id).first()
        if not resume:
            raise IntegrationServiceError("Resume not found", status_code=404)

    job = app.job
    if not job:
        raise IntegrationServiceError("Job not found for this application", status_code=404)

    job_dict = {
        "title": job.title,
        "company": job.company_name or "Unknown",
        "location": job.location or "",
        "description": job.description or "",
        "url": job.url or "",
    }

    from ..config import get_settings

    if not get_settings().legacy_resume_generator_enabled:
        raise IntegrationServiceError("CV builder is being rebuilt", status_code=503)

    from ..apply.resume_generator import ResumeGenerator

    generator = ResumeGenerator()
    result = generator.generate(job_dict)

    pdf_path = result.get("pdf", "")
    if pdf_path:
        from pathlib import Path

        if Path(pdf_path).exists():
            app.resume_path = pdf_path
            db.add_document(
                application_id,
                doc_type="resume",
                file_path=pdf_path,
                quality_score=0,
                truth_level="GENERATED",
            )
            db.commit()
            return {"application_id": application_id, "resume_path": pdf_path, "generated": True}

    raise IntegrationServiceError("Resume generation failed", status_code=500)


def svc_generate_cover_letter(
    db: Session, *, user_id: int, application_id: int, resume_id: Optional[int] = None, engine: str = "template"
) -> dict:
    """Generate a tailored cover letter for an application."""
    repo = ApplicationRepository(db)
    app = repo.get_by_id(application_id, user_id=user_id)
    if not app:
        raise IntegrationServiceError("Application not found", status_code=404)

    job = app.job
    if not job:
        raise IntegrationServiceError("Job not found for this application", status_code=404)

    job_dict = {
        "title": job.title,
        "company": job.company_name or "Unknown",
        "location": job.location or "",
        "description": job.description or "",
        "url": job.url or "",
    }

    from ..apply.resume_generator import ResumeGenerator

    generator = ResumeGenerator()
    result = generator.generate(job_dict)

    pdf_path = result.get("pdf", "")
    if pdf_path:
        from pathlib import Path

        if Path(pdf_path).exists():
            app.cover_letter_path = pdf_path
            db.add_document(
                application_id,
                doc_type="cover_letter",
                file_path=pdf_path,
                quality_score=0,
                truth_level="GENERATED",
            )
            db.commit()
            return {"application_id": application_id, "cover_letter_path": pdf_path, "generated": True}

    raise IntegrationServiceError("Cover letter generation failed", status_code=500)


# ── Digest ──────────────────────────────────────────────────────────────


def svc_get_digest(db: Session, *, user_id: int) -> dict:
    """Get the latest completed search run digest for the user."""
    run = (
        db.query(SearchRun)
        .filter(SearchRun.user_id == user_id, SearchRun.status == "completed")
        .order_by(SearchRun.completed_at.desc())
        .first()
    )
    if not run:
        return {"digest": None, "message": "No completed search runs"}

    prefs = db.query(SearchPreferences).filter_by(user_id=user_id).first()

    return {
        "digest": {
            "search_run_id": run.id,
            "jobs_discovered": run.jobs_discovered,
            "jobs_matched": run.jobs_matched,
            "created_at": run.completed_at.isoformat() if run.completed_at else None,
        },
        "preferences": {
            "frequency": prefs.frequency if prefs else None,
            "preferred_hour": prefs.preferred_hour if prefs else None,
            "timezone": prefs.timezone if prefs else None,
        },
        "message": f"{run.jobs_matched} jobs matched in latest digest",
    }


# ── Outreach ────────────────────────────────────────────────────────────


def svc_add_contact(
    db: Session,
    *,
    user_id: int,
    name: str,
    role: Optional[str] = None,
    company: Optional[str] = None,
    email: Optional[str] = None,
) -> dict:
    """Add a networking contact."""
    contact = Contact(
        user_id=user_id,
        name=name,
        role=role,
        company_name=company,
        email=email,
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return {
        "id": contact.id,
        "name": contact.name,
        "role": contact.role,
        "company": contact.company_name,
        "email": contact.email,
        "message": "Contact added",
    }


def svc_add_followup(
    db: Session,
    *,
    user_id: int,
    contact_id: int,
    company: Optional[str] = None,
    job_title: Optional[str] = None,
    priority: str = "medium",
) -> dict:
    """Schedule a follow-up."""
    contact = db.query(Contact).filter(Contact.id == contact_id, Contact.user_id == user_id).first()
    if not contact:
        raise IntegrationServiceError("Contact not found", status_code=404)

    followup = FollowUpSchedule(
        user_id=user_id,
        contact_id=contact_id,
        contact_name=contact.name,
        company=company or contact.company_name,
        job_title=job_title,
        priority=priority,
    )
    db.add(followup)
    db.commit()
    db.refresh(followup)
    return {
        "id": followup.id,
        "contact_id": followup.contact_id,
        "contact_name": followup.contact_name,
        "company": followup.company,
        "job_title": followup.job_title,
        "priority": followup.priority,
        "message": "Follow-up scheduled",
    }


# ── Digest send ─────────────────────────────────────────────────────────


def svc_send_digest(db: Session, *, user_id: int) -> dict:
    """Send the latest completed search digest to the user's connected channel."""
    from ..alerts.telegram import TelegramAlerter
    from ..models.user_telegram import UserTelegramConfig

    run = (
        db.query(SearchRun)
        .filter(SearchRun.user_id == user_id, SearchRun.status == "completed")
        .order_by(SearchRun.completed_at.desc())
        .first()
    )
    if not run:
        return {"sent": False, "message": "No completed search runs to send"}

    cfg = (
        db.query(UserTelegramConfig)
        .filter(UserTelegramConfig.user_id == user_id, UserTelegramConfig.connected == True)  # noqa: E712
        .first()
    )
    if not cfg or not cfg.chat_id:
        return {"sent": False, "message": "Telegram not connected"}

    jobs = (
        db.query(UserJobState)
        .filter(UserJobState.user_id == user_id, UserJobState.saved == True)  # noqa: E712
        .all()
    )
    job_list = [
        {
            "title": j.job.title if j.job else "Job",
            "company": j.job.company_name if j.job else "",
            "url": j.job.url if j.job else "",
        }
        for j in jobs
    ]

    try:
        from ..search.service import PersonalizedDigest

        digest = PersonalizedDigest().build(run, job_list)
    except Exception:
        digest = f"Your search found {run.jobs_matched} jobs."

        try:
            alerter = TelegramAlerter()
            sent = alerter.send_digest(cfg.chat_id, digest)
            return {"sent": bool(sent), "message": "Digest sent" if sent else "Send failed"}
        except Exception as e:
            return {"sent": False, "message": f"Send failed: {e}"}


# ── Command logging ──────────────────────────────────────────────────────


def log_command(
    db: Session,
    *,
    user_id: int,
    client: str,
    tool_name: str,
    arguments: Optional[dict],
    result: Optional[dict],
    status: str,
    error_message: Optional[str] = None,
    duration_ms: Optional[int] = None,
    ip_address: Optional[str] = None,
) -> None:
    """Record an AI connector tool invocation for audit trail.

    Arguments are stored truncated to avoid bloating the table with large
    payloads (e.g. full resume text). Errors are stored verbatim for debugging.
    """
    log = IntegrationCommandLog(
        user_id=user_id,
        client=client,
        tool_name=tool_name,
        arguments=_truncate_json(arguments),
        result_summary=_summarize_result(result),
        status=status,
        error_message=error_message,
        duration_ms=duration_ms,
        ip_address=ip_address,
    )
    db.add(log)
    db.commit()


def _truncate_json(data: Optional[dict], max_chars: int = 2000) -> Optional[str]:
    """Serialize dict to JSON, truncating to max_chars to avoid DB bloat."""
    if data is None:
        return None
    import json

    text = json.dumps(data, ensure_ascii=False)
    if len(text) > max_chars:
        text = text[: max_chars - 3] + "..."
    return text


def _summarize_result(result: Optional[dict]) -> Optional[str]:
    """Produce a short human-readable summary of a tool result."""
    if result is None:
        return None
    if isinstance(result, dict):
        if result.get("message"):
            return result["message"][:200]
        if result.get("score") is not None:
            return f"score={result['score']}"
        if result.get("jobs_found") is not None:
            return f"jobs_found={result['jobs_found']}"
        if result.get("sent") is not None:
            return f"sent={result['sent']}"
        return f"{len(result)} keys"
    return str(result)[:200]
