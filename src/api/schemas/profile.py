"""Profile schemas — request/response models for candidate profile management."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

# ── Candidate Profile ─────────────────────────────────────────────────


class CandidateProfileUpdate(BaseModel):
    """Partial update for candidate profile."""

    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    title: Optional[str] = None
    summary: Optional[str] = None
    years_experience: Optional[float] = None
    requires_sponsorship: Optional[bool] = None
    willing_to_relocate: Optional[bool] = None


class CandidateProfileResponse(BaseModel):
    """Candidate profile response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[int]
    name: str
    email: str
    phone: Optional[str]
    location: Optional[str]
    title: Optional[str]
    summary: Optional[str]
    years_experience: Optional[float]
    requires_sponsorship: bool
    willing_to_relocate: bool


# ── Skills ────────────────────────────────────────────────────────────


class SkillCreate(BaseModel):
    """Request to add a skill."""

    name: str
    category: Optional[str] = None
    proficiency: Optional[str] = None
    years_experience: Optional[float] = None
    is_primary: Optional[bool] = False


class SkillResponse(BaseModel):
    """Skill response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: Optional[str]
    proficiency: Optional[str]
    years_experience: Optional[float]
    is_primary: bool
    truth_level: str


# ── Experience ────────────────────────────────────────────────────────


class ExperienceCreate(BaseModel):
    """Request to add experience."""

    company: str
    role: str
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: Optional[bool] = False
    description: Optional[str] = None


class ExperienceResponse(BaseModel):
    """Experience response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    company: str
    role: str
    location: Optional[str]
    start_date: Optional[str]
    end_date: Optional[str]
    is_current: bool
    description: Optional[str]


# ── Career Preferences ────────────────────────────────────────────────


class CareerPreferencesUpdate(BaseModel):
    """Partial update for career preferences."""

    preferred_roles: Optional[str] = None
    min_salary: Optional[float] = None
    salary_currency: Optional[str] = None
    remote_only: Optional[bool] = None
    preferred_locations: Optional[str] = None
    min_company_size: Optional[int] = None
    max_company_size: Optional[int] = None
    preferred_industries: Optional[str] = None
    excluded_companies: Optional[str] = None


class CareerPreferencesResponse(BaseModel):
    """Career preferences response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_id: int
    preferred_roles: Optional[str]
    min_salary: Optional[float]
    salary_currency: Optional[str]
    remote_only: bool
    preferred_locations: Optional[str]
    min_company_size: Optional[int]
    max_company_size: Optional[int]
    preferred_industries: Optional[str]
    excluded_companies: Optional[str]


# ── Search Settings ───────────────────────────────────────────────────


class SearchSettingsUpdate(BaseModel):
    """Partial update for search settings."""

    frequency: Optional[str] = None
    preferred_hour: Optional[int] = None
    timezone: Optional[str] = None
    keywords: Optional[str] = None
    sources: Optional[str] = None
    min_match_score: Optional[float] = None
    max_results_per_search: Optional[int] = None


class SearchSettingsResponse(BaseModel):
    """Search settings response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    frequency: str
    preferred_hour: int
    timezone: str
    keywords: str
    sources: str
    min_match_score: float
    max_results_per_search: int
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
