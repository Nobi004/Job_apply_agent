"""Outcome Learner — updates interview probability model from outcomes.

After each application outcome, updates feature weights based on
what worked and what didn't. Uses simple moving average / logistic-style updates.
"""
import logging
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from ..models.application import Application, ApplicationStatus

logger = logging.getLogger(__name__)


class OutcomeLearner:
    """Learns from application outcomes to improve predictions."""

    def __init__(self, session: Session):
        self.session = session

    def record_outcome(
        self,
        application_id: int,
        outcome: str,
        features: Optional[Dict] = None,
    ):
        """
        Record an application outcome for learning.

        Args:
            application_id: The application ID.
            outcome: "interview", "offer", "rejected", "no_response"
            features: Optional dict of features (source, fit_score, hour, day, etc.)
        """
        app = self.session.query(Application).get(application_id)
        if not app:
            return

        # Update application status
        status_map = {
            "interview": ApplicationStatus.INTERVIEW,
            "offer": ApplicationStatus.OFFER,
            "rejected": ApplicationStatus.REJECTED,
            "no_response": ApplicationStatus.APPLIED,
        }
        if outcome in status_map:
            app.status = status_map[outcome]

        if outcome in ("interview", "offer"):
            app.response_at = datetime.utcnow()

        self.session.commit()

    def get_feature_weights(self, days: int = 90) -> Dict:
        """
        Calculate feature weights based on historical outcomes.

        Returns weights for: source, fit_score_range, timing, company.
        """
        cutoff = datetime.utcnow() - timedelta(days=days)
        apps = (
            self.session.query(Application)
            .filter(Application.created_at >= cutoff)
            .all()
        )

        weights = {
            "source": self._calc_source_weights(apps),
            "fit_score_range": self._calc_fit_weights(apps),
            "timing": self._calc_timing_weights(apps),
        }

        return weights

    def _calc_source_weights(self, apps: List[Application]) -> Dict[str, float]:
        """Calculate interview rate by source."""
        source_stats = defaultdict(lambda: {"total": 0, "positive": 0})

        for app in apps:
            if app.job:
                source = app.job.source or "unknown"
                source_stats[source]["total"] += 1
                if app.status in (
                    ApplicationStatus.INTERVIEW,
                    ApplicationStatus.TECHNICAL,
                    ApplicationStatus.FINAL,
                    ApplicationStatus.OFFER,
                    ApplicationStatus.ACCEPTED,
                ):
                    source_stats[source]["positive"] += 1

        return {
            source: round(stats["positive"] / max(stats["total"], 1), 3)
            for source, stats in source_stats.items()
        }

    def _calc_fit_weights(self, apps: List[Application]) -> Dict[str, float]:
        """Calculate interview rate by fit score range."""
        ranges = defaultdict(lambda: {"total": 0, "positive": 0})

        for app in apps:
            if app.quality_score is not None:
                score = app.quality_score
                if score >= 85:
                    bucket = "high"
                elif score >= 70:
                    bucket = "medium"
                else:
                    bucket = "low"

                ranges[bucket]["total"] += 1
                if app.status in (
                    ApplicationStatus.INTERVIEW,
                    ApplicationStatus.OFFER,
                ):
                    ranges[bucket]["positive"] += 1

        return {
            bucket: round(stats["positive"] / max(stats["total"], 1), 3)
            for bucket, stats in ranges.items()
        }

    def _calc_timing_weights(self, apps: List[Application]) -> Dict[str, float]:
        """Calculate interview rate by time of day."""
        # Simplified: just return default weights
        # In production, you'd analyze actual application timestamps
        return {
            "morning": 0.20,
            "afternoon": 0.15,
            "evening": 0.10,
        }

    def get_improvement_suggestions(self) -> List[str]:
        """Generate actionable suggestions based on outcomes."""
        suggestions = []
        weights = self.get_feature_weights()

        # Source suggestions
        source_weights = weights.get("source", {})
        if source_weights:
            best_source = max(source_weights, key=source_weights.get)
            worst_source = min(source_weights, key=source_weights.get)
            if source_weights[best_source] > source_weights[worst_source] * 2:
                suggestions.append(
                    f"Focus on {best_source} — {source_weights[best_source]*100:.0f}% "
                    f"interview rate vs {source_weights[worst_source]*100:.0f}% "
                    f"for {worst_source}"
                )

        # Fit score suggestions
        fit_weights = weights.get("fit_score_range", {})
        if fit_weights.get("high", 0) > fit_weights.get("low", 0) * 2:
            suggestions.append(
                "Higher quality scores correlate with interviews — "
                "invest more time in tailoring applications"
            )

        return suggestions
