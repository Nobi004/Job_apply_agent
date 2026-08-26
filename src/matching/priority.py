"""Application Priority Calculator.

Combines job fit score with opportunity quality and candidate preferences
to produce a final application priority score.
"""
from dataclasses import dataclass
from typing import Dict, Optional

from .fit_scorer import FitBreakdown


@dataclass
class ApplicationPriority:
    """Priority scoring for a job application."""

    fit_score: float
    opportunity_quality: float
    interview_probability: float
    candidate_preference: float
    final_priority: float
    tier: str  # "exceptional", "strong", "good", "consider", "skip"

    def to_dict(self) -> dict:
        return {
            "fit_score": round(self.fit_score, 1),
            "opportunity_quality": round(self.opportunity_quality, 1),
            "interview_probability": round(self.interview_probability, 1),
            "candidate_preference": round(self.candidate_preference, 1),
            "final_priority": round(self.final_priority, 1),
            "tier": self.tier,
        }


class ApplicationPriorityCalculator:
    """Calculates application priority from multiple signals."""

    def calculate(
        self,
        fit: FitBreakdown,
        job: Dict,
        preferences: Optional[Dict] = None,
    ) -> ApplicationPriority:
        """
        Calculate application priority.

        Priority = Fit × Opportunity Quality × Interview Probability × Preference

        Args:
            fit: FitBreakdown from JobFitScorer
            job: Job dict with metadata
            preferences: Optional candidate preferences dict
        """
        # Fit score (already 0-100)
        fit_score = fit.total

        # Opportunity quality (0-100)
        opportunity_quality = self._assess_opportunity_quality(job)

        # Interview probability estimate (0-100)
        interview_probability = self._estimate_interview_probability(
            fit, job
        )

        # Candidate preference alignment (0-100)
        candidate_preference = self._assess_preference_alignment(
            job, preferences or {}
        )

        # Weighted combination
        final_priority = (
            fit_score * 0.35
            + opportunity_quality * 0.25
            + interview_probability * 0.25
            + candidate_preference * 0.15
        )

        tier = self._get_tier(final_priority)

        return ApplicationPriority(
            fit_score=fit_score,
            opportunity_quality=opportunity_quality,
            interview_probability=interview_probability,
            candidate_preference=candidate_preference,
            final_priority=final_priority,
            tier=tier,
        )

    def _assess_opportunity_quality(self, job: Dict) -> float:
        """Assess the quality of the job opportunity itself."""
        score = 50.0  # Base
        job_desc = (job.get("description", "") or "").lower()

        # Salary signals
        if job.get("salary_min") or job.get("salary_max"):
            score += 10.0

        # Company signals
        if job.get("remote"):
            score += 5.0

        # Description quality (longer = usually more detailed = real posting)
        desc_len = len(job_desc)
        if desc_len > 2000:
            score += 10.0
        elif desc_len > 1000:
            score += 5.0
        elif desc_len < 200:
            score -= 10.0  # Suspiciously short

        # Positive signals
        positive = [
            "competitive salary", "benefits", "equity", "stock options",
            "unlimited pto", "flexible", "growth", "learning",
        ]
        for sig in positive:
            if sig in job_desc:
                score += 3.0

        return min(100.0, max(0.0, score))

    def _estimate_interview_probability(
        self, fit: FitBreakdown, job: Dict
    ) -> float:
        """Estimate probability of getting an interview."""
        base = 20.0  # Base probability

        # Fit score contribution
        base += fit.total * 0.4

        # Strong skills boost
        if fit.skill_fit >= 70:
            base += 15.0

        # Role match boost
        if fit.role_fit >= 80:
            base += 10.0

        # Experience fit
        if fit.experience_fit >= 80:
            base += 10.0

        # Seniority match
        if fit.seniority_fit >= 80:
            base += 5.0

        return min(100.0, max(0.0, base))

    def _assess_preference_alignment(
        self, job: Dict, preferences: Dict
    ) -> float:
        """Assess how well the job aligns with candidate preferences."""
        score = 70.0  # Default neutral

        # Remote preference
        if preferences.get("remote_only") and not job.get("remote"):
            score -= 30.0
        elif preferences.get("remote_only") and job.get("remote"):
            score += 15.0

        # Role preference
        preferred_roles = preferences.get("preferred_roles", "")
        if preferred_roles:
            job_title = (job.get("title", "") or "").lower()
            for role in preferred_roles.split(","):
                if role.strip().lower() in job_title:
                    score += 15.0
                    break

        # Salary preference
        min_salary = preferences.get("min_salary")
        if min_salary and job.get("salary_max"):
            if job["salary_max"] >= min_salary:
                score += 10.0
            else:
                score -= 15.0

        # Excluded companies
        excluded = preferences.get("excluded_companies", "")
        if excluded:
            company = (job.get("company", "") or "").lower()
            for exc in excluded.split(","):
                if exc.strip().lower() in company:
                    score -= 50.0
                    break

        return min(100.0, max(0.0, score))

    def _get_tier(self, priority: float) -> str:
        """Convert priority score to tier label."""
        if priority >= 80:
            return "exceptional"
        elif priority >= 65:
            return "strong"
        elif priority >= 50:
            return "good"
        elif priority >= 35:
            return "consider"
        else:
            return "skip"
