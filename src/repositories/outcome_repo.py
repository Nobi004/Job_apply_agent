"""Outcome repository — manages application outcome records."""
from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ..models.outcome import Outcome
from ..models.application import Application


class OutcomeRepository:
    """CRUD and analytics for Outcome model."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        application_id: int,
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

    def get_by_id(self, outcome_id: int) -> Optional[Outcome]:
        return self.session.get(Outcome, outcome_id)

    def get_by_application_id(self, application_id: int) -> Optional[Outcome]:
        result = self.session.execute(
            select(Outcome).where(Outcome.application_id == application_id)
        )
        return result.scalar_one_or_none()

    def get_all(self) -> List[Outcome]:
        result = self.session.execute(
            select(Outcome).order_by(Outcome.created_at.desc())
        )
        return list(result.scalars().all())

    def get_analytics(self) -> Dict[str, any]:
        """Calculate outcome analytics."""
        total = self.session.execute(
            select(func.count(Outcome.id))
        ).scalar() or 0

        if total == 0:
            return {
                "total_outcomes": 0,
                "response_rate": 0,
                "interview_rate": 0,
                "offer_rate": 0,
                "avg_response_days": 0,
                "avg_interviews": 0,
            }

        responded = self.session.execute(
            select(func.count(Outcome.id)).where(Outcome.final_status != "no_response")
        ).scalar() or 0

        interviews = self.session.execute(
            select(func.count(Outcome.id)).where(Outcome.interview_count > 0)
        ).scalar() or 0

        offers = self.session.execute(
            select(func.count(Outcome.id)).where(Outcome.final_status == "offer")
        ).scalar() or 0

        avg_response = self.session.execute(
            select(func.avg(Outcome.response_time_days)).where(Outcome.response_time_days.isnot(None))
        ).scalar() or 0

        avg_interviews = self.session.execute(
            select(func.avg(Outcome.interview_count))
        ).scalar() or 0

        return {
            "total_outcomes": total,
            "response_rate": round(responded / total * 100, 1),
            "interview_rate": round(interviews / total * 100, 1),
            "offer_rate": round(offers / total * 100, 1),
            "avg_response_days": round(float(avg_response), 1),
            "avg_interviews": round(float(avg_interviews), 1),
        }
