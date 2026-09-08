"""Outcome repository — manages application outcome records."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.outcome import Outcome


class OutcomeRepository:
    """CRUD and analytics for Outcome model."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        application_id: int,
        user_id: int,
        final_status: str = "",
        response_time_days: Optional[int] = None,
        interview_count: int = 0,
        offer_salary: Optional[float] = None,
        rejection_reason: str = "",
        lessons_learned: str = "",
    ) -> Outcome:
        """Create a new outcome record."""
        outcome = Outcome(
            application_id=application_id,
            user_id=user_id,
            final_status=final_status,
            response_time_days=response_time_days,
            interview_count=interview_count,
            offer_salary=offer_salary,
            rejection_reason=rejection_reason,
            lessons_learned=lessons_learned,
        )
        self.session.add(outcome)
        self.session.flush()
        return outcome

    def get_by_id(self, outcome_id: int, user_id: Optional[int] = None) -> Optional[Outcome]:
        outcome = self.session.get(Outcome, outcome_id)
        if outcome and user_id is not None and outcome.user_id != user_id:
            return None
        return outcome

    def get_by_application_id(self, application_id: int, user_id: Optional[int] = None) -> Optional[Outcome]:
        query = select(Outcome).where(Outcome.application_id == application_id)
        if user_id is not None:
            query = query.where(Outcome.user_id == user_id)
        result = self.session.execute(query)
        return result.scalar_one_or_none()

    def get_all(self, user_id: Optional[int] = None) -> List[Outcome]:
        query = select(Outcome)
        if user_id is not None:
            query = query.where(Outcome.user_id == user_id)
        result = self.session.execute(query.order_by(Outcome.created_at.desc()))
        return list(result.scalars().all())

    def get_analytics(self, user_id: Optional[int] = None) -> Dict[str, Any]:
        """Calculate outcome analytics, optionally scoped to user."""
        base_filter = [Outcome.user_id == user_id] if user_id else []

        total = self.session.execute(select(func.count(Outcome.id)).where(*base_filter)).scalar() or 0

        if total == 0:
            return {
                "total_outcomes": 0,
                "response_rate": 0,
                "interview_rate": 0,
                "offer_rate": 0,
                "avg_response_days": 0,
                "avg_interviews": 0,
            }

        responded = (
            self.session.execute(
                select(func.count(Outcome.id)).where(Outcome.final_status != "no_response", *base_filter)
            ).scalar()
            or 0
        )

        interviews = (
            self.session.execute(
                select(func.count(Outcome.id)).where(Outcome.interview_count > 0, *base_filter)
            ).scalar()
            or 0
        )

        offers = (
            self.session.execute(
                select(func.count(Outcome.id)).where(Outcome.final_status == "offer", *base_filter)
            ).scalar()
            or 0
        )

        avg_response = (
            self.session.execute(
                select(func.avg(Outcome.response_time_days)).where(Outcome.response_time_days.isnot(None), *base_filter)
            ).scalar()
            or 0
        )

        avg_interviews = (
            self.session.execute(select(func.avg(Outcome.interview_count)).where(*base_filter)).scalar() or 0
        )

        return {
            "total_outcomes": total,
            "response_rate": round(responded / total * 100, 1),
            "interview_rate": round(interviews / total * 100, 1),
            "offer_rate": round(offers / total * 100, 1),
            "avg_response_days": round(float(avg_response), 1),
            "avg_interviews": round(float(avg_interviews), 1),
        }
