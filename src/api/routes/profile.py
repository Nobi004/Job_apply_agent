"""Profile routes — CRUD for candidate profile, skills, experience, preferences."""

from typing import List
import os

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...models.candidate import (
    CandidateExperience,
    CandidateProfile,
    CandidateSkill,
    CareerPreference,
)
from ...models.search_preferences import SearchPreferences
from ..deps import get_current_user_id, get_db
from ..schemas.profile import (
    CandidateProfileResponse,
    CandidateProfileUpdate,
    CareerPreferencesResponse,
    CareerPreferencesUpdate,
    ExperienceCreate,
    ExperienceResponse,
    SearchSettingsResponse,
    SearchSettingsUpdate,
    SkillCreate,
    SkillResponse,
)

router = APIRouter(prefix="/profile", tags=["profile"])


def _get_profile(db: Session, user_id: int) -> CandidateProfile:
    """Get candidate profile for user, raise 404 if not found."""
    profile = db.query(CandidateProfile).filter_by(user_id=user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Candidate profile not found")
    return profile


def _get_career_preferences(db: Session, candidate_id: int) -> CareerPreference:
    """Get or create career preferences for candidate."""
    prefs = db.query(CareerPreference).filter_by(candidate_id=candidate_id).first()
    if not prefs:
        prefs = CareerPreference(
            candidate_id=candidate_id,
            preferred_roles="",
            preferred_locations="",
            preferred_industries="",
            excluded_companies="",
            salary_currency="USD",
            remote_only=False,
        )
        db.add(prefs)
        db.flush()
        db.refresh(prefs)
    return prefs


def _get_search_preferences(db: Session, user_id: int) -> SearchPreferences:
    """Get or create search preferences for user."""
    prefs = db.query(SearchPreferences).filter_by(user_id=user_id).first()
    if not prefs:
        prefs = SearchPreferences(user_id=user_id)
        db.add(prefs)
        db.flush()
    if os.getenv('FREE_DEMO') == 'true':
        prefs.frequency = 'manual'
        prefs.next_run_at = None
    return prefs


# ── Candidate Profile ─────────────────────────────────────────────────


@router.get("", response_model=CandidateProfileResponse)
def get_profile(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get the current user candidate profile."""
    profile = _get_profile(db, user_id)
    return CandidateProfileResponse.model_validate(profile.__dict__)


@router.put("", response_model=CandidateProfileResponse)
def update_profile(
    data: CandidateProfileUpdate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Update candidate profile (partial update)."""
    profile = _get_profile(db, user_id)

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(profile, field, value)

    db.flush()
    db.refresh(profile)
    return CandidateProfileResponse.model_validate(profile.__dict__)


# ── Skills ────────────────────────────────────────────────────────────


@router.get("/skills", response_model=List[SkillResponse])
def list_skills(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """List all skills for the current user."""
    profile = _get_profile(db, user_id)
    return [SkillResponse.model_validate(s.__dict__) for s in profile.skills]


@router.post("/skills", response_model=SkillResponse, status_code=201)
def add_skill(
    data: SkillCreate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Add a skill to the current user profile."""
    profile = _get_profile(db, user_id)

    skill = CandidateSkill(
        candidate_id=profile.id,
        name=data.name,
        category=data.category,
        proficiency=data.proficiency,
        years_experience=data.years_experience,
        is_primary=data.is_primary or False,
    )
    db.add(skill)
    db.flush()
    db.refresh(skill)
    return SkillResponse.model_validate(skill.__dict__)


@router.delete("/skills/{skill_id}", status_code=204)
def remove_skill(
    skill_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Remove a skill from the current user profile."""
    profile = _get_profile(db, user_id)

    skill = (
        db.query(CandidateSkill)
        .filter(
            CandidateSkill.id == skill_id,
            CandidateSkill.candidate_id == profile.id,
        )
        .first()
    )
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    db.delete(skill)
    db.flush()


# ── Experience ────────────────────────────────────────────────────────


@router.get("/experience", response_model=List[ExperienceResponse])
def list_experience(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """List all experience entries for the current user."""
    profile = _get_profile(db, user_id)
    return [ExperienceResponse.model_validate(e.__dict__) for e in profile.experiences]


@router.post("/experience", response_model=ExperienceResponse, status_code=201)
def add_experience(
    data: ExperienceCreate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Add experience to the current user profile."""
    profile = _get_profile(db, user_id)

    experience = CandidateExperience(
        candidate_id=profile.id,
        company=data.company,
        role=data.role,
        location=data.location,
        start_date=data.start_date,
        end_date=data.end_date,
        is_current=data.is_current or False,
        description=data.description,
    )
    db.add(experience)
    db.flush()
    db.refresh(experience)
    return ExperienceResponse.model_validate(experience.__dict__)


@router.delete("/experience/{exp_id}", status_code=204)
def remove_experience(
    exp_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Remove experience from the current user profile."""
    profile = _get_profile(db, user_id)

    experience = (
        db.query(CandidateExperience)
        .filter(
            CandidateExperience.id == exp_id,
            CandidateExperience.candidate_id == profile.id,
        )
        .first()
    )
    if not experience:
        raise HTTPException(status_code=404, detail="Experience not found")

    db.delete(experience)
    db.flush()


# ── Career Preferences ────────────────────────────────────────────────


@router.get("/preferences", response_model=CareerPreferencesResponse)
def get_preferences(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get career preferences. Creates defaults if none exist."""
    profile = _get_profile(db, user_id)
    prefs = _get_career_preferences(db, profile.id)  # type: ignore[arg-type]
    return CareerPreferencesResponse.model_validate(prefs.__dict__)


@router.put("/preferences", response_model=CareerPreferencesResponse)
def update_preferences(
    data: CareerPreferencesUpdate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Update career preferences (partial update)."""
    profile = _get_profile(db, user_id)
    prefs = _get_career_preferences(db, profile.id)  # type: ignore[arg-type]

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(prefs, field, value)

    db.flush()
    db.refresh(prefs)
    return CareerPreferencesResponse.model_validate(prefs.__dict__)


# ── Search Settings ───────────────────────────────────────────────────


@router.get("/search-settings", response_model=SearchSettingsResponse)
def get_search_settings(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get search settings. Creates defaults if none exist."""
    prefs = _get_search_preferences(db, user_id)
    return SearchSettingsResponse.model_validate(prefs.__dict__)


@router.put("/search-settings", response_model=SearchSettingsResponse)
def update_search_settings(
    data: SearchSettingsUpdate,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Update search settings (partial update)."""
    prefs = _get_search_preferences(db, user_id)

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(prefs, field, value)

    if os.getenv('FREE_DEMO') == 'true':
        prefs.frequency = 'manual'
        prefs.next_run_at = None

    db.flush()
    db.refresh(prefs)
    return SearchSettingsResponse.model_validate(prefs.__dict__)
