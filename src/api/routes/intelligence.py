"""Intelligence API Routes.

Market intelligence, salary negotiation, and skill trend endpoints.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any, Dict, List, Optional

from src.intelligence import MarketIntelligence, SalaryNegotiator, SkillTrends

router = APIRouter(prefix="/intelligence", tags=["Market Intelligence"])


# ── Request/Response Models ──

class JobData(BaseModel):
    title: str = ""
    description: str = ""
    company_name: str = ""
    location: str = ""
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    remote: bool = False
    visa_sponsorship: bool = False
    source: str = ""
    skills: List[str] = []


class MarketAnalysisRequest(BaseModel):
    jobs: List[JobData]
    days: int = 30


class NegotiationRequest(BaseModel):
    offer: Dict[str, Any]
    market_data: Optional[Dict[str, Any]] = None
    candidate_profile: Optional[Dict[str, Any]] = None


class TrendAnalysisRequest(BaseModel):
    jobs: List[JobData]
    previous_jobs: Optional[List[JobData]] = None
    timeframe_months: int = 6


# ── Endpoints ──

@router.post("/market/analyze")
async def analyze_market(request: MarketAnalysisRequest):
    """Analyze job market from scraped data."""
    analyzer = MarketIntelligence()
    jobs = [j.model_dump() for j in request.jobs]
    report = analyzer.analyze(jobs, days=request.days)
    return report.to_dict()


@router.post("/negotiate")
async def generate_negotiation(request: NegotiationRequest):
    """Generate salary negotiation strategy."""
    negotiator = SalaryNegotiator()
    plan = negotiator.negotiate(
        offer=request.offer,
        market_data=request.market_data,
        candidate_profile=request.candidate_profile,
    )
    return plan.to_dict()


@router.post("/trends/analyze")
async def analyze_trends(request: TrendAnalysisRequest):
    """Analyze skill demand trends."""
    analyzer = SkillTrends()
    jobs = [j.model_dump() for j in request.jobs]
    prev = [j.model_dump() for j in request.previous_jobs] if request.previous_jobs else None
    report = analyzer.analyze(jobs, previous_jobs=prev, timeframe_months=request.timeframe_months)
    return report.to_dict()


# ── Application Package ──


class ApplyPackageRequest(BaseModel):
    candidate_id: int = 1
    form_fields: Optional[List[Dict[str, str]]] = None


@router.post("/jobs/{job_id}/apply-package")
async def generate_apply_package(
    job_id: int,
    request: ApplyPackageRequest,
):
    """Generate a complete application package for a job.

    Assembles resume strategy, cover letter, screening answers,
    and validates the package for submission.
    """
    from src.db import create_session
    from src.models.job import Job
    from src.repositories.candidate_repo import CandidateRepository
    from src.intelligence.package_assembler import PackageAssembler

    session = create_session()
    try:
        job = session.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        candidate_repo = CandidateRepository(session)
        profile, skills = candidate_repo.build_scoring_profile(request.candidate_id)
        prefs = candidate_repo.get_preferences(request.candidate_id)

        preferences = {}
        if prefs:
            preferences = {
                "requires_sponsorship": prefs.requires_sponsorship,
                "remote_only": prefs.remote_only,
                "min_salary": prefs.min_salary,
                "excluded_companies": prefs.excluded_companies,
            }

        assembler = PackageAssembler(
            candidate_profile=profile,
            candidate_skills=skills,
            preferences=preferences,
        )

        job_dict = {
            "id": job.id,
            "title": job.title,
            "company": job.company_name,
            "description": job.description or "",
            "url": job.url or "",
        }

        package = assembler.assemble(
            job=job_dict,
            form_fields=request.form_fields,
        )

        return package.to_dict()
    finally:
        session.close()
