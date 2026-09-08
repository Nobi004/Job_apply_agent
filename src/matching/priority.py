"""Application Priority Calculator.

Computes a final application priority (0-100) and tier classification
from a FitBreakdown and job metadata. Used by the pipeline integration
to sort jobs by application priority.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from .fit_scorer import FitBreakdown


@dataclass
class PriorityResult:
    """Result of application priority calculation."""

    final_priority: float
    tier: str
    breakdown: Dict[str, float]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "final_priority": round(self.final_priority, 1),
            "tier": self.tier,
            "breakdown": {k: round(v, 1) for k, v in self.breakdown.items()},
        }


# Tier thresholds
_TIER_THRESHOLDS = [
    (80, "exceptional"),
    (60, "strong"),
    (40, "good"),
    (20, "consider"),
    (0, "skip"),
]

# Factor weights for priority calculation
_FACTOR_WEIGHTS = {
    "fit_score": 0.40,
    "role_fit": 0.15,
    "skill_fit": 0.15,
    "location_fit": 0.10,
    "compensation_fit": 0.10,
    "career_growth": 0.10,
}


class ApplicationPriorityCalculator:
    """Calculate application priority from fit breakdown and job metadata."""

    def calculate(
        self,
        fit: FitBreakdown,
        job: Dict[str, Any],
        preferences: Optional[Dict[str, Any]] = None,
    ) -> PriorityResult:
        """Compute final priority score and tier.

        Args:
            fit: FitBreakdown from the fit scorer.
            job: Job dict with metadata (title, remote, salary, etc.).
            preferences: Optional candidate preferences (remote_only, etc.).

        Returns:
            PriorityResult with final_priority, tier, and breakdown.
        """
        prefs = preferences or {}

        # Base priority from weighted fit factors
        base = (
            _FACTOR_WEIGHTS["fit_score"] * fit.total
            + _FACTOR_WEIGHTS["role_fit"] * fit.role_fit
            + _FACTOR_WEIGHTS["skill_fit"] * fit.skill_fit
            + _FACTOR_WEIGHTS["location_fit"] * fit.location_fit
            + _FACTOR_WEIGHTS["compensation_fit"] * fit.compensation_fit
            + _FACTOR_WEIGHTS["career_growth"] * fit.career_growth
        )

        # Bonuses
        bonus = 0.0
        if job.get("remote") and prefs.get("remote_only"):
            bonus += 5.0
        if fit.sponsorship_fit >= 70:
            bonus += 3.0
        if fit.total >= 75:
            bonus += 2.0

        # Penalties
        penalty = 0.0
        if prefs.get("remote_only") and not job.get("remote"):
            penalty += 15.0
        if fit.total < 30:
            penalty += 10.0

        final_priority = max(0.0, min(100.0, base + bonus - penalty))

        # Determine tier
        tier = "skip"
        for threshold, name in _TIER_THRESHOLDS:
            if final_priority >= threshold:
                tier = name
                break

        breakdown = {
            "base": base,
            "bonus": bonus,
            "penalty": penalty,
            "fit_total": fit.total,
        }

        return PriorityResult(
            final_priority=final_priority,
            tier=tier,
            breakdown=breakdown,
        )
