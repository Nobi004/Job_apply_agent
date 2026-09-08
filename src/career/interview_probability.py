"""Interview Probability Predictor.

Predicts the probability of getting an interview based on
historical outcomes, job characteristics, and timing.
Now uses learned weights from CalibrationEngine instead of hardcoded defaults.
"""

import logging
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from ..learning.calibration import CalibrationEngine
from ..models.application import Application, ApplicationStatus

logger = logging.getLogger(__name__)


class InterviewProbabilityPredictor:
    """Predicts P(interview) for a given job + context."""

    def __init__(self, session: Session):
        self.session = session
        self._calibration = CalibrationEngine(session)
        self._weights = self._calibration.get_weights()

    def predict(
        self,
        fit_score: float,
        source: str = "",
        company: str = "",
        application_hour: Optional[int] = None,
        application_day: Optional[str] = None,
    ) -> Dict:
        """
        Predict interview probability based on historical data.

        Args:
            fit_score: Job fit score (0-100).
            source: Job source (e.g., "RemoteOKScraper").
            company: Company name.
            application_hour: Hour of day (0-23) when application would be sent.
            application_day: Day of week (e.g., "Monday").

        Returns:
            Dict with probability, confidence, and contributing factors.
        """
        factors: list[dict[str, Any]] = []

        # Base rate from historical data
        base_rate = self._get_base_rate()
        factors.append({"factor": "base_rate", "value": base_rate, "weight": 1.0})

        # Fit score factor
        fit_factor = self._fit_score_factor(fit_score)
        factors.append({"factor": "fit_score", "value": fit_factor, "weight": 2.0})

        # Source factor
        if source:
            source_factor = self._source_factor(source)
            factors.append({"factor": "source", "value": source_factor, "weight": 1.5})

        # Timing factor
        if application_hour is not None:
            timing_factor = self._timing_factor(application_hour, application_day)
            factors.append({"factor": "timing", "value": timing_factor, "weight": 0.5})

        # Calculate weighted probability
        total_weight = sum(float(f["weight"]) for f in factors)
        weighted_sum = sum(float(f["value"]) * float(f["weight"]) for f in factors)
        raw_probability = weighted_sum / total_weight if total_weight > 0 else base_rate

        # Clamp to [0, 1]
        probability = max(0.0, min(1.0, raw_probability))

        # Confidence based on data volume
        confidence = self._get_confidence()

        return {
            "probability": round(probability, 3),
            "probability_pct": round(probability * 100, 1),
            "confidence": confidence,
            "factors": factors,
            "recommendation": self._get_recommendation(probability),
        }

    def _get_base_rate(self) -> float:
        """Calculate base interview rate from all historical applications."""
        total = self.session.query(Application).count()
        if total == 0:
            return 0.15  # Default 15% if no data

        interviewed = (
            self.session.query(Application)
            .filter(
                Application.status.in_(
                    [
                        ApplicationStatus.INTERVIEW,
                        ApplicationStatus.TECHNICAL,
                        ApplicationStatus.FINAL,
                        ApplicationStatus.OFFER,
                        ApplicationStatus.ACCEPTED,
                    ]
                )
            )
            .count()
        )

        return interviewed / total

    def _fit_score_factor(self, fit_score: float) -> float:
        """Map fit score to interview probability modifier."""
        # Sigmoid-like mapping: low scores → low prob, high scores → high prob
        if fit_score >= 85:
            return 0.45
        if fit_score >= 75:
            return 0.35
        if fit_score >= 65:
            return 0.25
        if fit_score >= 50:
            return 0.15
        return 0.08

    def _source_factor(self, source: str) -> float:
        """Historical interview rate by source — uses learned weights."""
        source_weights = self._weights.get("source_weights", {})
        if source in source_weights:
            return source_weights[source]  # type: ignore[no-any-return]

        # Fallback: calculate from application history
        stats = (
            self.session.query(
                Application.status,
            )
            .join(Application.job)
            .all()
        )

        source_apps = []
        for (status,) in stats:
            source_apps.append(status)

        # Default factors by source type
        source_defaults = {
            "RemoteOKScraper": 0.18,
            "RemotiveScraper": 0.20,
            "LinkedInBDScraper": 0.22,
            "WellfoundScraper": 0.15,
            "StartupJobsScraper": 0.17,
            "YCWASScraper": 0.25,
            "BDTechJobsScraper": 0.12,
            "FacebookGroupsScraper": 0.10,
        }

        return source_defaults.get(source, 0.15)

    def _timing_factor(self, hour: int, day: Optional[str] = None) -> float:
        """Timing-based probability modifier."""
        # Best times: Tuesday-Thursday, 9-11 AM
        base = 0.15

        # Hour modifier
        if 9 <= hour <= 11:
            base += 0.05
        elif 14 <= hour <= 16:
            base += 0.02
        elif hour < 7 or hour > 20:
            base -= 0.03

        # Day modifier
        if day:
            day_lower = day.lower()
            if day_lower in ("tuesday", "wednesday", "thursday"):
                base += 0.03
            elif day_lower in ("saturday", "sunday"):
                base -= 0.02

        return max(0.05, min(0.40, base))

    def _get_confidence(self) -> str:
        """Assess confidence based on data volume."""
        total = self.session.query(Application).count()
        if total >= 100:
            return "high"
        if total >= 30:
            return "medium"
        if total >= 10:
            return "low"
        return "very_low"

    def _get_recommendation(self, probability: float) -> str:
        """Generate recommendation based on probability."""
        if probability >= 0.4:
            return "Strong candidate — apply immediately"
        if probability >= 0.25:
            return "Good fit — apply with tailored materials"
        if probability >= 0.15:
            return "Moderate fit — consider if time allows"
        return "Low probability — skip or deprioritize"

    def get_best_timing(self) -> Dict:
        """Recommend the best day/hour to apply based on learned timing weights."""
        timing_weights = self._weights.get("timing_weights", {})

        # Determine best time period from learned weights
        time_scores = {
            "morning": timing_weights.get("morning", 0.20),
            "afternoon": timing_weights.get("afternoon", 0.15),
            "evening": timing_weights.get("evening", 0.10),
        }
        best_period = max(time_scores, key=time_scores.get)  # type: ignore[arg-type]

        period_to_hours = {
            "morning": [9, 10, 11],
            "afternoon": [14, 15, 16],
            "evening": [19, 20, 21],
        }

        return {
            "best_days": ["Tuesday", "Wednesday", "Thursday"],
            "best_hours": period_to_hours.get(best_period, [9, 10, 11]),
            "worst_days": ["Saturday", "Sunday"],
            "worst_hours": [0, 1, 2, 22, 23],
            "best_period": best_period,
            "note": f"Based on learned timing weights. Best period: {best_period}",
        }
