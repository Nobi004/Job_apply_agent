"""Application Planner.

Decides how to approach applying to a specific job based on
candidate profile, match results, and evidence coverage.
"""

import logging
from typing import Any, Dict, List, Optional

from .application_package import ApplicationStrategy

logger = logging.getLogger(__name__)


class ApplicationPlanner:
    """Decides application strategy for a specific job."""

    def __init__(
        self,
        candidate_profile: Dict[str, Any],
        candidate_skills: List[str],
        preferences: Optional[Dict[str, Any]] = None,
    ):
        self._profile = candidate_profile
        self._skills = [s.lower().strip() for s in candidate_skills]
        self._preferences = preferences or {}

    def plan(
        self,
        job: Dict[str, Any],
        match_report: Optional[Dict[str, Any]] = None,
        evidence_mapping: Optional[Dict[str, Any]] = None,
    ) -> ApplicationStrategy:
        """Determine application strategy for this job.

        Args:
            job: Job dictionary with title, description, company, etc.
            match_report: V2 match report (optional).
            evidence_mapping: Evidence mapping result (optional).

        Returns:
            ApplicationStrategy with all decisions made.
        """
        match_score = 0.0
        evidence_coverage = 0.0
        matched_requirements = []
        risks = []

        if match_report:
            match_score = match_report.get("score", 0)
            matched_requirements = match_report.get("matched_requirements", [])
            risks = match_report.get("risks", [])

        if evidence_mapping:
            evidence_coverage = evidence_mapping.get("overall_coverage", 0)
            if evidence_coverage == 0 and "covered_count" in evidence_mapping:
                covered = evidence_mapping.get("covered_count", 0)
                uncovered = evidence_mapping.get("uncovered_count", 0)
                total = covered + uncovered
                if total > 0:
                    evidence_coverage = (covered / total) * 100

        resume_variant = self._decide_resume_variant(job, match_report)
        cover_letter_style = self._decide_cover_letter_style(evidence_coverage, job)
        emphasis_areas = self._decide_emphasis(matched_requirements, risks, job)
        screening_approach = self._decide_screening_approach(evidence_coverage)
        priority = self._decide_priority(match_score, job)
        reasoning = self._build_reasoning(
            resume_variant,
            cover_letter_style,
            emphasis_areas,
            screening_approach,
            priority,
            match_score,
            evidence_coverage,
        )

        return ApplicationStrategy(
            resume_variant=resume_variant,
            cover_letter_style=cover_letter_style,
            emphasis_areas=emphasis_areas,
            screening_approach=screening_approach,
            priority=priority,
            reasoning=reasoning,
        )

    def _decide_resume_variant(
        self,
        job: Dict[str, Any],
        match_report: Optional[Dict[str, Any]],
    ) -> str:
        """Choose resume variant based on seniority alignment."""
        job_title = job.get("title", "").lower()
        _candidate_title = self._profile.get("current_title", "").lower()
        years = self._parse_years_experience()

        senior_keywords = ["senior", "staff", "principal", "lead", "director", "vp", "head of"]
        entry_keywords = ["junior", "entry", "intern", "associate", "graduate"]

        job_is_senior = any(kw in job_title for kw in senior_keywords)
        job_is_entry = any(kw in job_title for kw in entry_keywords)

        if job_is_senior and years >= 5:
            return "senior"
        if job_is_entry and years <= 2:
            return "entry_level"
        if job_is_senior and years < 3:
            return "standard"
        return "standard"

    def _decide_cover_letter_style(
        self,
        evidence_coverage: float,
        job: Dict[str, Any],
    ) -> str:
        """Choose cover letter generation approach.

        Evidence-backed when coverage is good, AI when coverage is low.
        """
        if evidence_coverage >= 40:
            return "evidence"
        return "ai"

    def _decide_emphasis(
        self,
        matched_requirements: List[Dict],
        risks: List[str],
        job: Dict[str, Any],
    ) -> List[str]:
        """Decide what to emphasize in the application."""
        emphasis = []

        for req in matched_requirements:
            strength = req.get("strength", "")
            if strength in ("strong", "moderate"):
                skill = req.get("skill_name", "")
                if skill:
                    emphasis.append(f"highlight_{skill}")

        if risks:
            emphasis.append("address_gaps")

        job_title = job.get("title", "").lower()
        if "senior" in job_title or "lead" in job_title:
            emphasis.append("leadership")

        if not emphasis:
            emphasis.append("general_fit")

        return emphasis

    def _decide_screening_approach(self, evidence_coverage: float) -> str:
        """Choose how to answer screening questions."""
        if evidence_coverage >= 50:
            return "evidence"
        if evidence_coverage >= 20:
            return "hybrid"
        return "ai"

    def _decide_priority(self, match_score: float, job: Dict[str, Any]) -> str:
        """Determine application priority."""
        remote_only = self._preferences.get("remote_only", False)
        is_remote = job.get("remote", False)

        if remote_only and not is_remote:
            return "low"

        excluded = self._preferences.get("excluded_companies", "")
        company = job.get("company", "")
        if excluded and company in excluded.split(","):
            return "low"

        if match_score >= 80:
            return "high"
        if match_score >= 60:
            return "normal"
        return "low"

    def _parse_years_experience(self) -> float:
        """Parse years of experience from profile."""
        raw = self._profile.get("years_experience", "0")
        if isinstance(raw, (int, float)):
            return float(raw)
        try:
            return float(str(raw).strip())
        except (ValueError, TypeError):
            return 0.0

    def _build_reasoning(
        self,
        resume_variant,
        cover_letter_style,
        emphasis_areas,
        screening_approach,
        priority,
        match_score,
        evidence_coverage,
    ) -> str:
        parts = []
        parts.append(f"Resume variant: {resume_variant}")
        parts.append(f"Cover letter: {cover_letter_style} (evidence coverage: {evidence_coverage:.0f}%)")
        parts.append(f"Screening: {screening_approach}")
        parts.append(f"Priority: {priority} (match score: {match_score:.0f})")
        if emphasis_areas:
            parts.append(f"Emphasis: {', '.join(emphasis_areas)}")
        return "; ".join(parts)
