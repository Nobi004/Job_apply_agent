"""Intelligence API Routes.

Market intelligence, salary negotiation, and skill trend endpoints.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ...intelligence import MarketIntelligence, SalaryNegotiator, SkillTrends
from ..deps import get_current_candidate_id, get_current_user_id

router = APIRouter(prefix="/intelligence", tags=["Market Intelligence"])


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


@router.post("/market/analyze")
async def analyze_market(
    request: MarketAnalysisRequest,
    user_id: int = Depends(get_current_user_id),
):
    """Analyze job market from scraped data."""
    analyzer = MarketIntelligence()
    jobs = [j.model_dump() for j in request.jobs]
    report = analyzer.analyze(jobs, days=request.days)
    return report.to_dict()


@router.post("/negotiate")
async def generate_negotiation(
    request: NegotiationRequest,
    user_id: int = Depends(get_current_user_id),
):
    """Generate salary negotiation strategy."""
    negotiator = SalaryNegotiator()
    plan = negotiator.negotiate(
        offer=request.offer,
        market_data=request.market_data,
        candidate_profile=request.candidate_profile,
    )
    return plan.to_dict()


@router.post("/trends/analyze")
async def analyze_trends(
    request: TrendAnalysisRequest,
    user_id: int = Depends(get_current_user_id),
):
    """Analyze skill demand trends."""
    analyzer = SkillTrends()
    jobs = [j.model_dump() for j in request.jobs]
    prev = [j.model_dump() for j in request.previous_jobs] if request.previous_jobs else None
    report = analyzer.analyze(jobs, previous_jobs=prev, timeframe_months=request.timeframe_months)
    return report.to_dict()


class ApplyPackageRequest(BaseModel):
    form_fields: Optional[List[Dict[str, str]]] = None


@router.post("/jobs/{job_id}/apply-package")
async def generate_apply_package(
    job_id: int,
    request: ApplyPackageRequest,
    user_id: int = Depends(get_current_user_id),
    candidate_id: int = Depends(get_current_candidate_id),
):
    """Generate a complete application package for a job."""
    from src.db import create_session
    from src.intelligence.package_assembler import PackageAssembler
    from src.models.job import Job
    from src.repositories.candidate_repo import CandidateRepository

    session = create_session()
    try:
        job = session.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        candidate_repo = CandidateRepository(session)
        profile, skills = candidate_repo.build_scoring_profile(candidate_id)
        prefs = candidate_repo.get_preferences(candidate_id)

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
