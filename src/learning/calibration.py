"""Calibration Engine — updates predictor weights from actual outcomes.

Closes the feedback loop: outcomes → calibration → improved predictions.
"""

import copy
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.application import Application
from ..models.feedback import MatchFeedback
from ..models.outcome import Outcome

logger = logging.getLogger(__name__)

# Where learned weights are persisted
WEIGHTS_DIR = Path(os.getenv("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "..", "data"))) / "calibration"
WEIGHTS_FILE = WEIGHTS_DIR / "learned_weights.json"

# Default weights
DEFAULT_WEIGHTS = {
    "source_weights": {
        "linkedin": 0.9,
        "indeed": 0.7,
        "glassdoor": 0.6,
        "company_site": 0.8,
        "referral": 1.0,
    },
    "timing_weights": {
        "discovery_to_prepared": 1.0,
        "prepared_to_submitted": 1.0,
        "submitted_to_interview": 1.0,
        "interview_to_offer": 1.0,
    },
    "match_weights": {
        "title": 1.0,
        "skills": 1.0,
        "location": 1.0,
        "salary": 1.0,
        "company": 1.0,
    },
    "feedback_weight": 0.3,
    "outcome_weight": 0.7,
    "min_samples_for_update": 5,
    "last_calibrated": None,
}


class CalibrationEngine:
    """Updates predictor weights from outcomes and feedback.

    Closes the feedback loop:
    1. Collect outcomes (hired, rejected, offer, etc.)
    2. Analyze which signals predicted well vs poorly
    3. Adjust weights to favor signals that led to positive outcomes
    4. Persist learned weights for use by InterviewProbabilityPredictor
    """

    def __init__(self, session: Session, user_id=None):
        self._session = session
        self._user_id = user_id
        self._weights = self._load_weights()

    def _weights_file(self) -> Path:
        if self._user_id is not None:
            return WEIGHTS_DIR / f"learned_weights_{self._user_id}.json"
        return WEIGHTS_FILE

    def _load_weights(self) -> Dict[str, Any]:
        """Load weights from file or use defaults (per-user when scoped)."""
        path = self._weights_file()
        if path.exists():
            try:
                with open(path) as f:
                    data = json.load(f)
                    defaults = copy.deepcopy(DEFAULT_WEIGHTS)
                    defaults.update(data)
                    return defaults
            except Exception:
                logger.warning("Failed to load calibration weights, using defaults")
        return copy.deepcopy(DEFAULT_WEIGHTS)

    def _save_weights(self) -> None:
        """Persist weights to file (per-user when scoped)."""
        path = self._weights_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(self._weights, f, indent=2)

    def get_weights(self) -> Dict[str, Any]:
        """Get current learned weights."""
        return self._weights.copy()

    def calibrate_from_outcomes(self, min_samples: int = 5) -> Dict[str, Any]:
        """Calibrate weights from actual outcomes.

        Analyzes outcomes to update source_weights and timing_weights.
        Returns calibration report.
        """
        q = select(Outcome)
        if self._user_id is not None:
            q = q.where(Outcome.user_id == self._user_id)
        outcomes = self._session.execute(q).scalars().all()

        if len(outcomes) < min_samples:
            return {
                "status": "insufficient_data",
                "samples": len(outcomes),
                "min_required": min_samples,
            }

        # Analyze source effectiveness
        source_outcomes = {}
        for o in outcomes:
            app = self._session.get(Application, o.application_id)
            if not app:
                continue
            source = getattr(app, "source", "unknown") or "unknown"
            if source not in source_outcomes:
                source_outcomes[source] = {"total": 0, "positive": 0}
            source_outcomes[source]["total"] += 1
            if o.final_status in ("offer", "accepted", "hired"):
                source_outcomes[source]["positive"] += 1

        # Update source weights based on success rate
        for source, stats in source_outcomes.items():
            if stats["total"] >= 2:
                success_rate = stats["positive"] / stats["total"]
                old_weight = self._weights["source_weights"].get(source, 0.5)
                # Blend: 70% old + 30% new evidence
                new_weight = old_weight * 0.7 + success_rate * 0.3
                self._weights["source_weights"][source] = round(new_weight, 3)

        # Analyze timing patterns
        timing: dict[str, list[float]] = {
            "discovery_to_prepared": [],
            "prepared_to_submitted": [],
            "submitted_to_interview": [],
            "interview_to_offer": [],
        }
        for o in outcomes:
            if o.response_time_days is not None:
                # Normalize: faster = better (cap at 60 days)
                normalized: float = max(0, 1 - o.response_time_days / 60)  # type: ignore[assignment]
                timing["submitted_to_interview"].append(normalized)
            if o.interview_count is not None and o.interview_count > 0:
                # More interviews = more engaged (but cap at 5)
                normalized = min(1.0, o.interview_count / 5)  # type: ignore[assignment]
                timing["interview_to_offer"].append(normalized)

        for key, values in timing.items():
            if values:
                avg = sum(values) / len(values)
                old = self._weights["timing_weights"].get(key, 1.0)
                self._weights["timing_weights"][key] = round(old * 0.7 + avg * 0.3, 3)

        self._weights["last_calibrated"] = datetime.now(timezone.utc).isoformat()
        self._save_weights()

        return {
            "status": "calibrated",
            "samples_used": len(outcomes),
            "source_weights_updated": list(source_outcomes.keys()),
            "timing_weights_updated": list(k for k, v in timing.items() if v),
            "new_source_weights": self._weights["source_weights"],
            "new_timing_weights": self._weights["timing_weights"],
        }

    def calibrate_from_feedback(self, min_samples: int = 3) -> Dict[str, Any]:
        """Calibrate match weights from user feedback.

        Uses feedback ratings to adjust which match signals matter most.
        """
        feedbacks = self._session.execute(select(MatchFeedback).where(MatchFeedback.rating.isnot(None))).scalars().all()
        if self._user_id is not None:
            feedbacks = [fb for fb in feedbacks if getattr(fb, "user_id", None) in (None, self._user_id)]
            # Prefer DB-level when user_id present: re-query scoped
            try:
                feedbacks = (
                    self._session.execute(
                        select(MatchFeedback).where(
                            MatchFeedback.rating.isnot(None),
                            MatchFeedback.user_id == self._user_id,
                        )
                    )
                    .scalars()
                    .all()
                )
            except Exception:
                pass

        if len(feedbacks) < min_samples:
            return {
                "status": "insufficient_data",
                "samples": len(feedbacks),
                "min_required": min_samples,
            }

        # Analyze missing signals to adjust match weights
        signal_impact = {}
        for fb in feedbacks:
            rating = fb.rating
            if fb.missing_signals:
                for signal in fb.missing_signals.split(","):
                    signal = signal.strip()
                    if signal not in signal_impact:
                        signal_impact[signal] = {"total_rating": 0, "count": 0}
                    signal_impact[signal]["total_rating"] += rating  # type: ignore[assignment]
                    signal_impact[signal]["count"] += 1

        # Signals that appear in low-rated feedback need more weight
        for signal, stats in signal_impact.items():
            if stats["count"] >= 2:
                avg_rating = stats["total_rating"] / stats["count"]
                if avg_rating < 3:
                    # Low ratings: increase weight for this signal
                    current = self._weights["match_weights"].get(signal, 1.0)
                    self._weights["match_weights"][signal] = round(current * 1.15, 3)
                elif avg_rating > 4:
                    # High ratings: this signal is well-calibrated
                    current = self._weights["match_weights"].get(signal, 1.0)
                    self._weights["match_weights"][signal] = round(current * 0.95, 3)

        self._weights["last_calibrated"] = datetime.now(timezone.utc).isoformat()
        self._save_weights()

        return {
            "status": "calibrated",
            "samples_used": len(feedbacks),
            "signals_analyzed": list(signal_impact.keys()),
            "new_match_weights": self._weights["match_weights"],
        }

    def calibrate_all(self) -> Dict[str, Any]:
        """Run full calibration from outcomes and feedback."""
        outcome_result = self.calibrate_from_outcomes()
        feedback_result = self.calibrate_from_feedback()
        return {
            "outcomes": outcome_result,
            "feedback": feedback_result,
            "weights": self._weights,
        }

    def reset_to_defaults(self) -> None:
        """Reset weights to defaults (for testing or manual override)."""
        self._weights = copy.deepcopy(DEFAULT_WEIGHTS)
        self._weights["last_calibrated"] = datetime.now(timezone.utc).isoformat()
        self._save_weights()
