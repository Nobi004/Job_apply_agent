"""ATS Resume Scanner API routes."""
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ...ai.features.ats_scanner import ATSScanner
from ...ai.features.resume_optimizer import ResumeOptimizer
from ...ai.features.skill_gap_analyzer import SkillGapAnalyzer

router = APIRouter(prefix="/ats", tags=["ats"])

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
def scan_resume(req: ScanRequest):
    """Scan a resume for ATS compatibility and keyword matching.

    Returns an ATSScanResult with scores, section detection, keyword analysis,
    formatting issues, and improvement recommendations.
    """
    scanner = ATSScanner()
    result = scanner.scan(
        resume_text=req.resume_text,
        job_description=req.job_description,
        candidate_skills=req.candidate_skills,
    )
    return result.to_dict()


@router.post("/optimize")
def optimize_resume(req: OptimizationRequest):
    """Get prioritized resume optimization suggestions.

    Takes an ATS scan result (run /ats/scan first) and generates a plan
    of specific changes with expected score impact.
    """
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
def analyze_skill_gap(req: SkillGapRequest):
    """Analyze skill gaps between candidate and job requirements.

    Returns matched skills, missing skills, partial matches,
    and prioritized learning suggestions.
    """
    analyzer = SkillGapAnalyzer()
    report = analyzer.analyze(
        candidate_skills=req.candidate_skills,
        job_description=req.job_description,
        candidate_resume=req.candidate_resume,
        proficiency_map=req.proficiency_map,
    )
    return report.to_dict()
