"""Resume Strategy.

Orchestrates resume customization for a specific job application.
Wraps EvidenceSelector with strategy-aware behavior from ApplicationPlanner.
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..apply.resume_engine import EvidenceSelector

logger = logging.getLogger(__name__)


@dataclass
class ResumeData:
    """Ready-to-render resume data."""

    title: str = ""
    summary: str = ""
    skills: List[Dict] = field(default_factory=list)
    experiences: List[Dict] = field(default_factory=list)
    projects: List[Dict] = field(default_factory=list)
    variant: str = "standard"
    highlights: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "summary": self.summary,
            "skills": self.skills,
            "experiences": self.experiences,
            "projects": self.projects,
            "variant": self.variant,
            "highlights": self.highlights,
        }


class ResumeStrategy:
    """Builds tailored resume data for a specific application."""

    def __init__(
        self,
        candidate_profile: Dict[str, Any],
        candidate_skills: List[str],
        evidence_store=None,
    ):
        self._profile = candidate_profile
        self._skills = candidate_skills
        self._evidence_store = evidence_store
        self._selector = EvidenceSelector()

    def build(
        self,
        job: Dict[str, Any],
        strategy: Optional[Dict[str, Any]] = None,
        evidence_summary: Optional[Dict[str, Any]] = None,
    ) -> ResumeData:
        """Build resume data for this specific application.

        Args:
            job: Job dict with title, description, company, etc.
            strategy: ApplicationStrategy dict (optional).
            evidence_summary: From EvidenceStore.get_evidence_summary() (optional).

        Returns:
            ResumeData ready for rendering.
        """
        if evidence_summary is None:
            evidence_summary = self._build_default_evidence_summary()

        emphasis_areas = []
        resume_variant = "standard"
        if strategy:
            emphasis_areas = strategy.get("emphasis_areas", [])
            resume_variant = strategy.get("resume_variant", "standard")

        job_desc = job.get("description", "")
        job_title = job.get("title", "")

        skills = self._select_skills(evidence_summary, job_desc, emphasis_areas)
        experiences = self._select_experiences(evidence_summary, job_desc)
        projects = self._select_projects(evidence_summary, job_desc)

        summary = self._selector.generate_summary(
            job_desc,
            candidate_title=self._profile.get("current_title", "AI Engineer"),
            years_experience=str(self._profile.get("years_experience", "1.5+")),
        )
        title = self._selector.generate_title(job_title)

        highlights = self._build_highlights(skills, experiences, emphasis_areas)

        return ResumeData(
            title=title,
            summary=summary,
            skills=skills,
            experiences=experiences,
            projects=projects,
            variant=resume_variant,
            highlights=highlights,
        )

    def get_renderer_config(self, resume_data: ResumeData) -> Dict[str, Any]:
        """Convert ResumeData to resume.generator.js config format."""
        config: Dict[str, Any] = {
            "personal": {
                "name": self._profile.get("name", ""),
                "email": self._profile.get("email", ""),
                "phone": self._profile.get("phone", ""),
                "location": self._profile.get("location", ""),
                "linkedin": self._profile.get("linkedin", ""),
                "github": self._profile.get("github", ""),
            },
            "title": resume_data.title,
            "summary": resume_data.summary,
            "skills": [],
            "experience": [],
            "projects": [],
        }

        for skill_cat in resume_data.skills:
            config["skills"].append(
                {
                    "category": skill_cat.get("category", ""),
                    "items": skill_cat.get("items", ""),
                }
            )

        for exp in resume_data.experiences:
            config["experience"].append(
                {
                    "company": exp.get("company", ""),
                    "role": exp.get("role", ""),
                    "dates": exp.get("dates", ""),
                    "bullets": exp.get("bullets", []),
                }
            )

        for proj in resume_data.projects:
            config["projects"].append(
                {
                    "name": proj.get("name", ""),
                    "description": proj.get("description", ""),
                    "technologies": proj.get("technologies", ""),
                }
            )

        return config

    def _select_skills(
        self,
        evidence_summary: Dict,
        job_desc: str,
        emphasis_areas: List[str],
    ) -> List[Dict]:
        all_skills = evidence_summary.get("skills", [])
        selected = self._selector.select_skills(all_skills, job_desc)

        if "address_gaps" in emphasis_areas:
            return selected

        return selected

    def _select_experiences(self, evidence_summary: Dict, job_desc: str) -> List[Dict]:
        all_experiences = evidence_summary.get("experiences", [])
        return self._selector.select_experiences(all_experiences, job_desc)

    def _select_projects(self, evidence_summary: Dict, job_desc: str) -> List[Dict]:
        all_projects = evidence_summary.get("projects", [])
        return self._selector.select_projects(all_projects, job_desc)

    def _build_highlights(
        self,
        skills: List[Dict],
        experiences: List[Dict],
        emphasis_areas: List[str],
    ) -> List[str]:
        highlights = []

        for area in emphasis_areas:
            if area.startswith("highlight_"):
                skill_name = area.replace("highlight_", "")
                highlights.append(f"Emphasized skill: {skill_name}")

        if "leadership" in emphasis_areas:
            highlights.append("Leadership experience highlighted")

        if "address_gaps" in emphasis_areas:
            highlights.append("Gaps addressed in cover letter")

        if not highlights:
            highlights.append("Standard application package")

        return highlights

    def _build_default_evidence_summary(self) -> Dict[str, Any]:
        """Build a minimal evidence summary from profile and skills."""
        skills_text = ", ".join(self._skills[:15])
        return {
            "profile": {
                "title": self._profile.get("current_title", "AI Engineer"),
                "years_experience": self._profile.get("years_experience", "1.5+"),
            },
            "skills": [{"category": "Technical Skills", "items": skills_text}],
            "experiences": [],
            "projects": [],
        }
