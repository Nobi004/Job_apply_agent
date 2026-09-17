"""Evidence Store — structured candidate evidence management.

This module provides CRUD operations for candidate evidence and
a migration path from the legacy user_data.json format.
"""

import json
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from ..models import (
    CandidateEducation,
    CandidateExperience,
    CandidateProfile,
    CandidateProject,
    CandidateSkill,
    CareerPreference,
    ExperienceAchievement,
)


class EvidenceStore:
    """Manages candidate evidence in the database."""

    def __init__(self, session: Session, user_id=None):
        self.session = session
        self._user_id = user_id

    # === Profile ===

    def get_or_create_profile(self, name: str, email: str, **kwargs) -> CandidateProfile:
        """Get existing profile or create new one (user-scoped when user_id set)."""
        q = self.session.query(CandidateProfile).filter_by(email=email)
        if self._user_id is not None:
            # Prefer user_id ownership; fall back to email only for legacy single-user.
            owned = q.filter(CandidateProfile.user_id == self._user_id).first()
            if owned:
                profile = owned
                profile.name = name
                for key, value in kwargs.items():
                    if hasattr(profile, key):
                        setattr(profile, key, value)
                self.session.commit()
                return profile
            # Do not overwrite another user's email-owned profile.
            existing_other = q.first()
            if existing_other and getattr(existing_other, "user_id", None) not in (None, self._user_id):
                raise ValueError("Profile email already owned by another user")
            profile = CandidateProfile(name=name, email=email, user_id=self._user_id, **kwargs)
            self.session.add(profile)
            self.session.commit()
            return profile
        profile = q.first()
        if profile:
            profile.name = name
            for key, value in kwargs.items():
                if hasattr(profile, key):
                    setattr(profile, key, value)
        else:
            profile = CandidateProfile(name=name, email=email, **kwargs)
            self.session.add(profile)
        self.session.commit()
        return profile

    def get_profile(self, email: str) -> Optional[CandidateProfile]:
        """Get profile by email (user-scoped when user_id set)."""
        q = self.session.query(CandidateProfile).filter_by(email=email)
        if self._user_id is not None:
            q = q.filter(CandidateProfile.user_id == self._user_id)
        return q.first()

    # === Skills ===

    def add_skill(
        self,
        candidate_id: int,
        name: str,
        category: str = None,
        proficiency: str = None,
        years_experience: float = None,
        is_primary: bool = False,
        truth_level: str = "USER_PROVIDED",
    ) -> CandidateSkill:
        """Add a skill to candidate profile."""
        skill = CandidateSkill(
            candidate_id=candidate_id,
            name=name,
            category=category,
            proficiency=proficiency,
            years_experience=years_experience,
            is_primary=is_primary,
            truth_level=truth_level,
        )
        self.session.add(skill)
        self.session.commit()
        return skill

    def get_skills(self, candidate_id: int) -> List[CandidateSkill]:
        """Get all skills for a candidate."""
        return self.session.query(CandidateSkill).filter_by(candidate_id=candidate_id).all()

    def get_skill_names(self, candidate_id: int) -> List[str]:
        """Get list of skill names."""
        skills = self.get_skills(candidate_id)
        return [s.name.lower() for s in skills]

    # === Experience ===

    def add_experience(
        self,
        candidate_id: int,
        company: str,
        role: str,
        location: str = None,
        start_date: str = None,
        end_date: str = None,
        is_current: bool = False,
        description: str = None,
        truth_level: str = "USER_PROVIDED",
    ) -> CandidateExperience:
        """Add work experience."""
        exp = CandidateExperience(
            candidate_id=candidate_id,
            company=company,
            role=role,
            location=location,
            start_date=start_date,
            end_date=end_date,
            is_current=is_current,
            description=description,
            truth_level=truth_level,
        )
        self.session.add(exp)
        self.session.commit()
        return exp

    def add_achievement(
        self,
        experience_id: int,
        description: str,
        metric: str = None,
        truth_level: str = "USER_PROVIDED",
    ) -> ExperienceAchievement:
        """Add achievement to an experience entry."""
        achievement = ExperienceAchievement(
            experience_id=experience_id,
            description=description,
            metric=metric,
            truth_level=truth_level,
        )
        self.session.add(achievement)
        self.session.commit()
        return achievement

    def get_experiences(self, candidate_id: int) -> List[CandidateExperience]:
        """Get all experiences for a candidate."""
        return (
            self.session.query(CandidateExperience)
            .filter_by(candidate_id=candidate_id)
            .order_by(CandidateExperience.is_current.desc())
            .all()
        )

    # === Projects ===

    def add_project(
        self,
        candidate_id: int,
        name: str,
        description: str = None,
        url: str = None,
        technologies: str = None,
        metrics: str = None,
        truth_level: str = "USER_PROVIDED",
    ) -> CandidateProject:
        """Add a project."""
        project = CandidateProject(
            candidate_id=candidate_id,
            name=name,
            description=description,
            url=url,
            technologies=technologies,
            metrics=metrics,
            truth_level=truth_level,
        )
        self.session.add(project)
        self.session.commit()
        return project

    def get_projects(self, candidate_id: int) -> List[CandidateProject]:
        """Get all projects for a candidate."""
        return self.session.query(CandidateProject).filter_by(candidate_id=candidate_id).all()

    # === Education ===

    def add_education(
        self,
        candidate_id: int,
        institution: str,
        degree: str,
        field: str = None,
        graduation_year: int = None,
        truth_level: str = "USER_PROVIDED",
    ) -> CandidateEducation:
        """Add education entry."""
        edu = CandidateEducation(
            candidate_id=candidate_id,
            institution=institution,
            degree=degree,
            field=field,
            graduation_year=graduation_year,
            truth_level=truth_level,
        )
        self.session.add(edu)
        self.session.commit()
        return edu

    def get_education(self, candidate_id: int) -> List[CandidateEducation]:
        """Get all education entries."""
        return self.session.query(CandidateEducation).filter_by(candidate_id=candidate_id).all()

    # === Preferences ===

    def set_preferences(
        self,
        candidate_id: int,
        preferred_roles: str = None,
        min_salary: float = None,
        remote_only: bool = False,
        preferred_locations: str = None,
        excluded_companies: str = None,
    ) -> CareerPreference:
        """Set or update career preferences."""
        prefs = self.session.query(CareerPreference).filter_by(candidate_id=candidate_id).first()
        if prefs:
            if preferred_roles is not None:
                prefs.preferred_roles = preferred_roles
            if min_salary is not None:
                prefs.min_salary = min_salary
            prefs.remote_only = remote_only
            if preferred_locations is not None:
                prefs.preferred_locations = preferred_locations
            if excluded_companies is not None:
                prefs.excluded_companies = excluded_companies
        else:
            prefs = CareerPreference(
                candidate_id=candidate_id,
                preferred_roles=preferred_roles,
                min_salary=min_salary,
                remote_only=remote_only,
                preferred_locations=preferred_locations,
                excluded_companies=excluded_companies,
            )
            self.session.add(prefs)
        self.session.commit()
        return prefs

    def get_preferences(self, candidate_id: int) -> Optional[CareerPreference]:
        """Get career preferences."""
        return self.session.query(CareerPreference).filter_by(candidate_id=candidate_id).first()

    # === Evidence Query Helpers ===

    def get_evidence_summary(self, candidate_id: int) -> Dict:
        """Get a structured summary of all candidate evidence."""
        profile = self.session.query(CandidateProfile).get(candidate_id)
        if not profile:
            return {}

        return {
            "name": profile.name,
            "email": profile.email,
            "title": profile.title,
            "years_experience": profile.years_experience,
            "skills": [
                {
                    "name": s.name,
                    "category": s.category,
                    "proficiency": s.proficiency,
                    "truth_level": s.truth_level,
                }
                for s in self.get_skills(candidate_id)
            ],
            "experiences": [
                {
                    "company": e.company,
                    "role": e.role,
                    "is_current": e.is_current,
                    "achievements": [{"description": a.description, "metric": a.metric} for a in e.achievements],
                }
                for e in self.get_experiences(candidate_id)
            ],
            "projects": [
                {
                    "name": p.name,
                    "description": p.description,
                    "technologies": p.technologies,
                    "metrics": p.metrics,
                }
                for p in self.get_projects(candidate_id)
            ],
            "education": [
                {
                    "institution": e.institution,
                    "degree": e.degree,
                    "field": e.field,
                }
                for e in self.get_education(candidate_id)
            ],
        }

    # === Legacy Migration ===

    def migrate_from_user_data(self, user_data_path: str) -> CandidateProfile:
        """Migrate from legacy user_data.json to structured evidence."""
        with open(user_data_path, encoding="utf-8") as f:
            data = json.load(f)

        personal = data.get("personal_info", {})
        professional = data.get("professional", {})
        work_auth = data.get("work_authorization", {})

        # Create profile
        profile = self.get_or_create_profile(
            name=personal.get("full_name", ""),
            email=personal.get("email", ""),
            phone=personal.get("phone"),
            location=personal.get("location"),
            title=professional.get("current_title"),
            summary=professional.get("summary"),
            years_experience=None,  # Parse from "1.5+" later
            requires_sponsorship=work_auth.get("requires_sponsorship", False),
            willing_to_relocate=work_auth.get("willing_to_relocate", True),
        )

        # Add skills
        for skill_name in professional.get("skills", []):
            # Skip if skill already exists
            existing = self.session.query(CandidateSkill).filter_by(candidate_id=profile.id, name=skill_name).first()
            if not existing:
                self.add_skill(
                    candidate_id=profile.id,
                    name=skill_name,
                    category="technical",
                )

        # Set preferences
        self.set_preferences(
            candidate_id=profile.id,
            preferred_roles=professional.get("target_role"),
        )

        return profile
