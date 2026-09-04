"""Feedback Repository — CRUD for MatchFeedback."""
import logging
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.feedback import MatchFeedback

logger = logging.getLogger(__name__)


class FeedbackRepository:
    """CRUD operations for MatchFeedback."""

    def __init__(self, session: Session):
        self._session = session

    def create(
        self,
        user_id: int,
        candidate_id: int,
        match_id: int,
        job_id: int,
        rating: int,
        application_id: Optional[int] = None,
        recommendation_followed: Optional[int] = None,
        reason: Optional[str] = None,
        missing_signals: Optional[str] = None,
        preferred_action: Optional[str] = None,
    ) -> MatchFeedback:
        """Create a new feedback record."""
        if not 1 <= rating <= 5:
            raise ValueError("Rating must be between 1 and 5")

        fb = MatchFeedback(
            user_id=user_id,
            candidate_id=candidate_id,
            match_id=match_id,
            job_id=job_id,
            application_id=application_id,
            rating=rating,
            recommendation_followed=recommendation_followed,
            reason=reason,
            missing_signals=missing_signals,
            preferred_action=preferred_action,
        )
        self._session.add(fb)
        self._session.commit()
        return fb

    def get_by_id(self, feedback_id: int) -> Optional[MatchFeedback]:
        """Get feedback by ID."""
        return self._session.get(MatchFeedback, feedback_id)

    def get_by_match(self, match_id: int) -> List[MatchFeedback]:
        """Get all feedback for a match."""
        result = self._session.execute(
            select(MatchFeedback).where(MatchFeedback.match_id == match_id)
        )
        return list(result.scalars().all())

    def get_by_candidate(self, candidate_id: int, limit: int = 100) -> List[MatchFeedback]:
        """Get recent feedback by candidate."""
        result = self._session.execute(
            select(MatchFeedback)
            .where(MatchFeedback.candidate_id == candidate_id)
            .order_by(MatchFeedback.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    def get_average_rating(self, candidate_id: Optional[int] = None) -> float:
        """Get average rating, optionally filtered by candidate."""
        query = select(MatchFeedback.rating)
        if candidate_id is not None:
            query = query.where(MatchFeedback.candidate_id == candidate_id)
        result = self._session.execute(query)
        ratings = [r for (r,) in result.all()]
        return round(sum(ratings) / len(ratings), 2) if ratings else 0.0

    def get_action_distribution(self, candidate_id: Optional[int] = None) -> Dict[str, int]:
        """Get distribution of preferred actions."""
        query = select(MatchFeedback.preferred_action)
        if candidate_id is not None:
            query = query.where(MatchFeedback.candidate_id == candidate_id)
        result = self._session.execute(query)
        actions = {}
        for (action,) in result.all():
            if action:
                actions[action] = actions.get(action, 0) + 1
        return actions

    def get_recommendation_rate(self, candidate_id: Optional[int] = None) -> float:
        """Get rate at which recommendations were followed."""
        query = select(MatchFeedback.recommendation_followed)
        if candidate_id is not None:
            query = query.where(MatchFeedback.candidate_id == candidate_id)
        result = self._session.execute(query)
        followed = [row[0] for row in result.all() if row[0] is not None]
        if not followed:
            return 0.0
        total = len(followed)
        yes_count = sum(1 for f in followed if f == 1)
        return round(yes_count / total * 100, 1)

    def get_missing_signals_summary(self, candidate_id: Optional[int] = None) -> List[str]:
        """Get all reported missing signals."""
        query = select(MatchFeedback.missing_signals)
        if candidate_id is not None:
            query = query.where(MatchFeedback.candidate_id == candidate_id)
        result = self._session.execute(query)
        signals = [s for (s,) in result.all() if s]
        return signals
