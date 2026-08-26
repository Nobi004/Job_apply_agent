"""Why This Job? — Explainable job recommendation engine.

Generates human-readable explanations for why a job is a good (or bad) fit,
including specific strengths, risks, and an application strategy.
"""
from typing import Dict, List

from .fit_scorer import FitBreakdown


class JobExplainer:
    """Generates explainable job recommendations."""

    def explain(self, job: Dict, fit: FitBreakdown) -> str:
        """Generate a full explanation for a job recommendation.

        Args:
            job: Job dict with title, company, description, etc.
            fit: FitBreakdown from JobFitScorer.

        Returns:
            Multi-line explanation string.
        """
        lines = []

        # Header
        score = round(fit.total)
        label = self._get_score_label(fit.total)
        lines.append(f"{score}/100 — {label}")
        lines.append("")

        # Strengths
        if fit.strengths:
            lines.append("Why:")
            for s in fit.strengths:
                lines.append(f"  + {s}")
            lines.append("")

        # Risks
        if fit.risks:
            lines.append("Risks:")
            for r in fit.risks:
                lines.append(f"  ! {r}")
            lines.append("")

        # Recommendation
        recommendation = self._get_recommendation(fit)
        lines.append(f"Recommendation: {recommendation}")
        lines.append("")

        # Application strategy
        strategy = self._get_application_strategy(job, fit)
        if strategy:
            lines.append("Application strategy:")
            for i, step in enumerate(strategy, 1):
                lines.append(f"  {i}. {step}")

        return "\n".join(lines)

    def explain_short(self, job: Dict, fit: FitBreakdown) -> str:
        """Generate a one-line explanation."""
        score = round(fit.total)
        label = self._get_score_label(fit.total)
        company = job.get("company", "Unknown")
        title = job.get("title", "Unknown")
        return f"{score}/100 {label} — {title} at {company}"

    def _get_score_label(self, score: float) -> str:
        """Get human-readable label for score."""
        if score >= 85:
            return "Strong Apply"
        elif score >= 70:
            return "Good Fit"
        elif score >= 55:
            return "Consider"
        elif score >= 40:
            return "Weak Fit"
        else:
            return "Not Recommended"

    def _get_recommendation(self, fit: FitBreakdown) -> str:
        """Get application recommendation."""
        if fit.total >= 85:
            return "APPLY — High-confidence match"
        elif fit.total >= 70:
            return "APPLY — Good opportunity"
        elif fit.total >= 55:
            return "CONSIDER — Review requirements carefully"
        elif fit.total >= 40:
            return "SKIP — Low match probability"
        else:
            return "DO NOT APPLY — Significant mismatches"

    def _get_application_strategy(
        self, job: Dict, fit: FitBreakdown
    ) -> List[str]:
        """Generate application strategy steps."""
        strategy = []
        job_desc = (job.get("description", "") or "").lower()

        # Always lead with strongest evidence
        if fit.skill_fit >= 70:
            strategy.append("Lead with strongest skill matches in cover letter")

        if fit.role_fit >= 80:
            strategy.append("Emphasize direct role experience")

        # Address risks
        if fit.experience_fit < 60:
            strategy.append(
                "Address experience gap by highlighting transferable skills"
            )

        if fit.sponsorship_fit < 50:
            strategy.append(
                "Clarify visa sponsorship requirements early"
            )

        # Tailor to job type
        if "startup" in job_desc:
            strategy.append(
                "Highlight ability to work independently and ship fast"
            )
        if "enterprise" in job_desc or "large" in job_desc:
            strategy.append(
                "Emphasize experience with large-scale systems"
            )

        # Skill-specific strategy
        if "typescript" in job_desc:
            strategy.append(
                "Be honest about TypeScript experience level"
            )

        return strategy
