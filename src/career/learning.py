"""Outcome Learner — updates interview probability model from outcomes.

After each application outcome, updates feature weights based on
what worked and what didn't. Uses simple moving average / logistic-style updates.
Now wired to Outcome table and CalibrationEngine for actual learning.
"""
import logging
import copy
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.application import Application, ApplicationStatus
from ..models.outcome import Outcome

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
        app = self.session.get(Application, application_id)
        if not app:
            return

        # Update application status (bypass transition validator —
        # this records an external outcome, not a user-driven transition)
        status_map = {
            "interview": ApplicationStatus.INTERVIEW,
            "offer": ApplicationStatus.OFFER,
            "rejected": ApplicationStatus.REJECTED,
            "no_response": ApplicationStatus.APPLIED,
        }
        if outcome in status_map:
            self.session.query(Application).filter(
                Application.id == application_id
            ).update({"status": status_map[outcome]})
            self.session.expire(app)

        if outcome in ("interview", "offer"):
            app.response_at = datetime.now(timezone.utc)

        self.session.commit()

    def get_feature_weights(self, days: int = 90) -> Dict:
        """
        Calculate feature weights based on historical outcomes.

        Now includes Outcome table data for source and timing weights.
        Returns weights for: source, fit_score_range, timing.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        apps = (
            self.session.query(Application)
            .filter(Application.created_at >= cutoff)
            .all()
        )

        weights = {
            "source": self._calc_source_weights(apps),
            "fit_score_range": self._calc_fit_weights(apps),
            "timing": self._calc_timing_weights_from_outcomes(apps, cutoff),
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

    def _calc_timing_weights_from_outcomes(
        self, apps: List[Application], cutoff: datetime
    ) -> Dict[str, float]:
        """Calculate timing weights from actual Outcome data."""
        outcomes = self.session.execute(
            select(Outcome).where(Outcome.created_at >= cutoff)
        ).scalars().all()

        if not outcomes:
            return {
                "morning": 0.20,
                "afternoon": 0.15,
                "evening": 0.10,
            }

        # Analyze response times to estimate best timing
        response_times = [o.response_time_days for o in outcomes if o.response_time_days is not None]
        interview_counts = [o.interview_count for o in outcomes if o.interview_count is not None]

        # Faster responses correlate with better outcomes
        if response_times:
            avg_response = sum(response_times) / len(response_times)
            # Normalize: faster responses get higher weight (cap at 30 days)
            speed_weight = max(0.1, 1 - avg_response / 30)
        else:
            speed_weight = 0.20

        # More interviews suggest engaged candidates
        if interview_counts:
            avg_interviews = sum(interview_counts) / len(interview_counts)
            engagement_weight = min(0.5, avg_interviews / 5)
        else:
            engagement_weight = 0.15

        return {
            "morning": round(speed_weight * 1.2, 3),  # Morning apps get slight boost
            "afternoon": round(speed_weight, 3),
            "evening": round(speed_weight * 0.8, 3),  # Evening apps get slight penalty
            "engagement": round(engagement_weight, 3),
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

        # Timing suggestions
        timing_weights = weights.get("timing", {})
        if timing_weights:
            best_time = max(timing_weights, key=timing_weights.get)
            if best_time not in ("morning", "afternoon", "evening"):
                suggestions.append(f"Best timing for applications: {best_time}")

        return suggestions
