"""Tracking Analytics — event-based lifecycle tracking and outcome analytics."""

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..events.triggers import event_bus
from ..models.application import Application, ApplicationEvent, ApplicationStatus
from ..models.outcome import Outcome

logger = logging.getLogger(__name__)


class TrackingAnalytics:
    """Analytics over application lifecycle events and outcomes."""

    def __init__(self, session: Session, user_id: Optional[int] = None):
        self._session = session
        self._user_id = user_id

    def _user_filter(self, model):
        """Return a filter clause for user scoping if user_id is set."""
        if self._user_id is not None:
            return model.user_id == self._user_id
        return True

    def get_lifecycle_summary(self, days: int = 90) -> Dict[str, Any]:
        """Get summary of application lifecycle over time period."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        apps = (
            self._session.execute(
                select(Application).where(
                    self._user_filter(Application),
                    Application.created_at >= cutoff,
                )
            )
            .scalars()
            .all()
        )

        total = len(apps)
        if total == 0:
            return self._empty_summary()

        by_status: Dict[str, int] = {}
        for app in apps:
            status = app.status.value if hasattr(app.status, "value") else str(app.status)
            by_status[status] = by_status.get(status, 0) + 1

        applied = sum(
            1
            for a in apps
            if a.applied_at
            and a.applied_at >= cutoff
            or a.status
            in (
                ApplicationStatus.SUBMITTED,
                ApplicationStatus.VERIFIED,
                ApplicationStatus.SCREENING,
                ApplicationStatus.INTERVIEW,
                ApplicationStatus.TECHNICAL,
                ApplicationStatus.FINAL,
                ApplicationStatus.OFFER,
                ApplicationStatus.ACCEPTED,
            )
        )
        interviewed = by_status.get("interview", 0) + by_status.get("technical", 0) + by_status.get("final", 0)
        offers = by_status.get("offer", 0) + by_status.get("accepted", 0)
        rejected = by_status.get("rejected", 0)
        waiting = by_status.get("waiting_for_review", 0) + by_status.get("approved", 0)

        return {
            "period_days": days,
            "total_applications": total,
            "by_status": by_status,
            "applied": applied,
            "interviewed": interviewed,
            "offers": offers,
            "rejected": rejected,
            "waiting_review": waiting,
            "response_rate": round((applied - rejected) / max(applied, 1) * 100, 1),
            "interview_rate": round(interviewed / max(applied, 1) * 100, 1),
            "offer_rate": round(offers / max(applied, 1) * 100, 1),
        }

    def get_event_timeline(self, application_id: int) -> List[Dict[str, Any]]:
        """Get event timeline for an application (ownership-checked)."""
        if self._user_id is not None:
            owner = (
                self._session.execute(
                    select(Application.id).where(
                        Application.id == application_id,
                        Application.user_id == self._user_id,
                    )
                )
                .scalar_one_or_none()
            )
            if owner is None:
                return []
        events = (
            self._session.execute(
                select(ApplicationEvent)
                .where(ApplicationEvent.application_id == application_id)
                .order_by(ApplicationEvent.created_at.asc())
            )
            .scalars()
            .all()
        )

        return [
            {
                "from_status": e.from_status,
                "to_status": e.to_status,
                "trigger": e.trigger,
                "details": e.details,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ]

    def get_outcome_summary(self, days: int = 90) -> Dict[str, Any]:
        """Get summary of recorded outcomes."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        outcomes = (
            self._session.execute(
                select(Outcome).where(
                    self._user_filter(Outcome),
                    Outcome.created_at >= cutoff,
                )
            )
            .scalars()
            .all()
        )

        total = len(outcomes)
        if total == 0:
            return {
                "total_outcomes": 0,
                "by_status": {},
                "avg_response_days": 0,
                "avg_interviews": 0,
                "avg_offer_salary": 0,
            }

        by_status: Dict[str, int] = {}
        for o in outcomes:
            status = str(o.final_status) if o.final_status else "unknown"
            by_status[status] = by_status.get(status, 0) + 1

        response_days = [o.response_time_days for o in outcomes if o.response_time_days is not None]
        interviews = [o.interview_count for o in outcomes if o.interview_count is not None]
        salaries = [o.offer_salary for o in outcomes if o.offer_salary is not None]

        return {
            "total_outcomes": total,
            "by_status": by_status,
            "avg_response_days": round(sum(response_days) / len(response_days), 1) if response_days else 0,
            "avg_interviews": round(sum(interviews) / len(interviews), 1) if interviews else 0,
            "avg_offer_salary": round(sum(salaries) / len(salaries), 2) if salaries else 0,
        }

    def get_conversion_funnel(self, days: int = 90) -> Dict[str, Any]:
        """Get conversion funnel from discovery to outcome."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        apps = (
            self._session.execute(
                select(Application).where(
                    self._user_filter(Application),
                    Application.created_at >= cutoff,
                )
            )
            .scalars()
            .all()
        )

        total = len(apps)
        prepared = sum(
            1
            for a in apps
            if a.status
            in (
                ApplicationStatus.PREPARED,
                ApplicationStatus.WAITING_FOR_REVIEW,
                ApplicationStatus.APPROVED,
                ApplicationStatus.SUBMITTED,
                ApplicationStatus.VERIFIED,
                ApplicationStatus.SCREENING,
                ApplicationStatus.INTERVIEW,
                ApplicationStatus.TECHNICAL,
                ApplicationStatus.FINAL,
                ApplicationStatus.OFFER,
                ApplicationStatus.ACCEPTED,
            )
        )
        applied = sum(
            1
            for a in apps
            if a.applied_at
            and a.applied_at >= cutoff
            or a.status
            in (
                ApplicationStatus.SUBMITTED,
                ApplicationStatus.VERIFIED,
                ApplicationStatus.SCREENING,
                ApplicationStatus.INTERVIEW,
                ApplicationStatus.TECHNICAL,
                ApplicationStatus.FINAL,
                ApplicationStatus.OFFER,
                ApplicationStatus.ACCEPTED,
            )
        )
        interviewed = sum(
            1
            for a in apps
            if a.status
            in (
                ApplicationStatus.INTERVIEW,
                ApplicationStatus.TECHNICAL,
                ApplicationStatus.FINAL,
                ApplicationStatus.OFFER,
                ApplicationStatus.ACCEPTED,
            )
        )
        offered = sum(
            1
            for a in apps
            if a.status
            in (
                ApplicationStatus.OFFER,
                ApplicationStatus.ACCEPTED,
            )
        )

        return {
            "period_days": days,
            "discovered": total,
            "prepared": prepared,
            "applied": applied,
            "interviewed": interviewed,
            "offered": offered,
            "conversion_rates": {
                "prepared_to_applied": round(applied / max(prepared, 1) * 100, 1),
                "applied_to_interviewed": round(interviewed / max(applied, 1) * 100, 1),
                "interviewed_to_offered": round(offered / max(interviewed, 1) * 100, 1),
                "overall": round(offered / max(total, 1) * 100, 1),
            },
        }

    def get_bus_events(self, event_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get events from the in-process event bus."""
        events = event_bus.get_history(event_name)
        return [
            {
                "name": e.name,
                "data": e.data,
                "source": e.source,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
            }
            for e in events
        ]

    def _empty_summary(self) -> Dict[str, Any]:
        return {
            "period_days": 90,
            "total_applications": 0,
            "by_status": {},
            "applied": 0,
            "interviewed": 0,
            "offers": 0,
            "rejected": 0,
            "waiting_review": 0,
            "response_rate": 0,
            "interview_rate": 0,
            "offer_rate": 0,
        }
