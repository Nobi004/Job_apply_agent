"""Outreach API Routes.

Endpoints for personalized outreach generation and LinkedIn strategy.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from ...ai.features.outreach_engine import OutreachEngine
from ...automation.linkedin import LinkedInAutomation

router = APIRouter(prefix="/outreach", tags=["Outreach"])


# ── Request/Response Models ──


class Recipient(BaseModel):
    name: str = ""
    role: str = ""
    company: str = ""
    linkedin_url: str = ""
    shared_connections: List[str] = []
    recent_posts: List[Dict[str, str]] = []


class CandidateProfile(BaseModel):
    name: str = ""
    title: str = ""
    skills: List[str] = []
    experience_years: int = 0
    achievements: List[str] = []


class JobContext(BaseModel):
    title: str = ""
    description: str = ""
    company: str = ""


class OutreachRequest(BaseModel):
    recipient: Recipient
    candidate_profile: Optional[CandidateProfile] = None
    job_context: Optional[JobContext] = None
    channels: List[str] = ["cold_email", "linkedin_dm"]
    tone: str = "professional"


class LinkedInOutreachRequest(BaseModel):
    target_profiles: List[Dict[str, Any]]
    candidate_profile: Optional[Dict[str, Any]] = None


# ── Endpoints ──


@router.post("/generate")
async def generate_outreach(request: OutreachRequest):
    """Generate personalized outreach messages."""
    from fastapi import Depends, HTTPException

    from ...admin.pauses import PauseActive, require_unpaused_strict
    from ...db import create_session

    _db = create_session()
    try:
        try:
            require_unpaused_strict(_db, "outreach")
        except PauseActive as e:
            raise HTTPException(status_code=503, detail=str(e))
    finally:
        _db.close()
    engine = OutreachEngine()
    plan = engine.generate(
        recipient=request.recipient.model_dump(),
        candidate_profile=request.candidate_profile.model_dump() if request.candidate_profile else None,
        job_context=request.job_context.model_dump() if request.job_context else None,
        channels=request.channels,
        tone=request.tone,
    )
    return plan.to_dict()


@router.post("/linkedin/plan")
async def plan_linkedin_outreach(request: LinkedInOutreachRequest):
    """Plan LinkedIn outreach strategy."""
    from fastapi import HTTPException

    from ...admin.pauses import PauseActive, require_unpaused_strict
    from ...db import create_session

    _db = create_session()
    try:
        try:
            require_unpaused_strict(_db, "outreach")
        except PauseActive as e:
            raise HTTPException(status_code=503, detail=str(e))
    finally:
        _db.close()
    automation = LinkedInAutomation()
    strategy = automation.plan_outreach(
        target_profiles=request.target_profiles,
        candidate_profile=request.candidate_profile,
    )
    return strategy.to_dict()
