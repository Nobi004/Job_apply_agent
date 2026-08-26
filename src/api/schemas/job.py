"""Job API schemas."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class JobResponse(BaseModel):
    """Job response schema."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company_name: str
    location: Optional[str] = None
    url: Optional[str] = None
    source: Optional[str] = None
    description: Optional[str] = None
    remote: Optional[bool] = None
    tags: Optional[str] = None
    total_score: Optional[float] = 0
    applied: Optional[bool] = False
    role_fit: Optional[float] = 0
    skill_fit: Optional[float] = 0
    experience_fit: Optional[float] = 0
    seniority_fit: Optional[float] = 0
    location_fit: Optional[float] = 0
    compensation_fit: Optional[float] = 0
    domain_fit: Optional[float] = 0
    company_fit: Optional[float] = 0
    sponsorship_fit: Optional[float] = 0
    career_growth: Optional[float] = 0
    created_at: Optional[datetime] = None
    interview_probability: Optional[float] = None


class JobListResponse(BaseModel):
    """Paginated job list response."""
    items: List[JobResponse]
    total: int
    page: int
    limit: int


class JobSearchRequest(BaseModel):
    """Job search request."""
    keywords: Optional[List[str]] = None
    source: Optional[str] = None
    min_score: Optional[float] = None
    company: Optional[str] = None
    location: Optional[str] = None
    remote: Optional[bool] = None
    page: int = 1
    limit: int = 20
