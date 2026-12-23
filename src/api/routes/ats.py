"""ATS Resume Scanner API routes."""

import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...ai.features.ats_scanner import ATSScanner
from ...ai.features.resume_optimizer import ResumeOptimizer
from ...ai.features.skill_gap_analyzer import SkillGapAnalyzer
from ...models.candidate import CandidateProfile
from ...models.job import Job
from ...models.resume import Resume
from ...models.user import User
from ..deps import get_db, require_verified

router = APIRouter(prefix="/ats", tags=["ats"])


@contextmanager
def _metered(db: Session, user_id: int, request: Request):
    """Reserve one ats.scan_completed unit; consume on success, release on error."""
    from ...entitlements import guard, settle_failure, settle_success

    op_key = f"ats:{request.headers.get('Idempotency-Key') or uuid.uuid4().hex}"
    guard(db, user_id, "ats.scan_completed", op_key)
    try:
        yield
    except Exception:
        try:
            settle_failure(db, op_key)
        except Exception:
            pass
        raise
    settle_success(db, op_key)


class ATSCheckRequest(BaseModel):
    """Score a library resume against a saved job or pasted JD."""

    resume_id: int
    job_id: int | None = None
    jd_text: str | None = None


@router.post("/check")
def check_resume_against_job(
    data: ATSCheckRequest,
    request: Request,
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """Score any resume against any job (saved) or pasted description."""
    if bool(data.job_id) == bool(data.jd_text):
        raise HTTPException(status_code=400, detail="Provide exactly one of job_id or jd_text")
    with _metered(db, int(current_user.id), request):
        resume = db.query(Resume).filter(Resume.id == data.resume_id, Resume.user_id == current_user.id).first()
        if not resume:
            raise HTTPException(status_code=404, detail="Resume not found")
        try:
            storage_path = str(resume.storage_path)
            if storage_path.startswith("users/"):
                from ...storage.factory import get_storage_backend

                raw = get_storage_backend().get(key=storage_path)
            else:
                with open(storage_path, "rb") as f:
                    raw = f.read()
        except (OSError, FileNotFoundError, ValueError):
            raise HTTPException(status_code=404, detail="Resume file missing")
        from ...resume.extraction import EmptyDocument, UnsupportedType, extract_text

        try:
            resume_text = extract_text(str(resume.original_filename or "resume"), raw)
        except (UnsupportedType, EmptyDocument) as e:
            raise HTTPException(status_code=400, detail=str(e))
        if data.job_id is not None:
            job = db.query(Job).filter(Job.id == data.job_id).first()
            if not job:
                raise HTTPException(status_code=404, detail="Job not found")
            job_description = f"{job.title}\n{job.company_name}\n{job.description or ''}"
        else:
            job_description = (data.jd_text or "")[:20000]
        profile = db.query(CandidateProfile).filter_by(user_id=current_user.id).first()
        skills = [s.name for s in profile.skills] if profile else []
        scanner = ATSScanner()
        result = scanner.scan(
            resume_text=resume_text,
            job_description=job_description,
            candidate_skills=skills,
        ).to_dict()
        resume.ats_last_score = result.get("overall_score")  # type: ignore[assignment]
        resume.ats_checked_at = datetime.now(timezone.utc)  # type: ignore[assignment]
        db.commit()
        return {
            "score": result.get("overall_score", 0),
            "gaps": result.get("keyword_gaps", []),
            "suggestions": result.get("content_issues", []) + result.get("formatting_issues", []),
            "resume_id": resume.id,
            "job_id": data.job_id,
        }


# ── Request/Response schemas ────────────────────────────────────────────


class ScanRequest(BaseModel):
    resume_text: str = Field(..., description="Plain text content of the resume")
    job_description: str = Field("", description="Target job description for matching")
    candidate_skills: Optional[List[str]] = Field(None, description="Candidate's known skills")


class OptimizationRequest(BaseModel):
    resume_text: str
    job_description: str = ""
    candidate_skills: Optional[List[str]] = None
    candidate_profile: Optional[dict] = None


class SkillGapRequest(BaseModel):
    candidate_skills: List[str]
    job_description: str
    candidate_resume: str = ""
    proficiency_map: Optional[dict] = None


# ── Endpoints ──────────────────────────────────────────────────────────


@router.post("/scan")
def scan_resume(
    req: ScanRequest,
    request: Request,
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """Scan a resume for ATS compatibility and keyword matching.

    Returns an ATSScanResult with scores, section detection, keyword analysis,
    formatting issues, and improvement recommendations.
    """
    with _metered(db, int(current_user.id), request):
        scanner = ATSScanner()
        result = scanner.scan(
            resume_text=req.resume_text,
            job_description=req.job_description,
            candidate_skills=req.candidate_skills,
        )
        return result.to_dict()


@router.post("/optimize")
def optimize_resume(
    req: OptimizationRequest,
    request: Request,
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """Get prioritized resume optimization suggestions.

    Takes an ATS scan result (run /ats/scan first) and generates a plan
    of specific changes with expected score impact.
    """
    with _metered(db, int(current_user.id), request):
        # First scan the resume
        scanner = ATSScanner()
        scan_result = scanner.scan(
            resume_text=req.resume_text,
            job_description=req.job_description,
            candidate_skills=req.candidate_skills,
        )

        # Then generate optimization plan
        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(
            scan_result=scan_result,
            job_description=req.job_description,
            candidate_profile=req.candidate_profile,
        )
        return plan.to_dict()


@router.post("/skill-gap")
def analyze_skill_gap(
    req: SkillGapRequest,
    request: Request,
    current_user: User = Depends(require_verified),
    db: Session = Depends(get_db),
):
    """Analyze skill gaps between candidate and job requirements.

    Returns matched skills, missing skills, partial matches,
    and prioritized learning suggestions.
    """
    with _metered(db, int(current_user.id), request):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(
            candidate_skills=req.candidate_skills,
            job_description=req.job_description,
            candidate_resume=req.candidate_resume,
            proficiency_map=req.proficiency_map,
        )
        return report.to_dict()
