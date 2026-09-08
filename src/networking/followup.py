"""Follow-up engine for scheduling and tracking follow-up messages.

Manages follow-up schedules, reminders, and automated message generation
for maintaining relationships with recruiters and hiring managers.

Supports both in-memory (for tests) and database persistence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .outreach import OutreachContext, OutreachGenerator, OutreachType


class FollowUpPriority(Enum):
    """Priority levels for follow-ups."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class FollowUpStatus(Enum):
    """Status of a follow-up."""

    PENDING = "pending"
    SENT = "sent"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    OVERDUE = "overdue"


DEFAULT_INTERVALS = {
    FollowUpPriority.LOW: timedelta(days=14),
    FollowUpPriority.MEDIUM: timedelta(days=7),
    FollowUpPriority.HIGH: timedelta(days=3),
    FollowUpPriority.URGENT: timedelta(days=1),
}


@dataclass
class FollowUpScheduleData:
    """In-memory follow-up schedule (used when no DB session)."""

    id: Optional[int] = None
    contact_id: int = 0
    contact_name: str = ""
    company: str = ""
    job_title: str = ""
    outreach_type: OutreachType = OutreachType.FOLLOW_UP
    scheduled_date: datetime = field(default_factory=datetime.utcnow)
    priority: FollowUpPriority = FollowUpPriority.MEDIUM
    status: FollowUpStatus = FollowUpStatus.PENDING
    message_template: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    sent_at: Optional[datetime] = None


@dataclass
class FollowUpReminder:
    """A reminder for a follow-up."""

    schedule_id: int
    remind_at: datetime
    message: str = ""
    sent: bool = False


# Backward compatibility alias
FollowUpSchedule = FollowUpScheduleData


class FollowUpEngine:
    """Manages follow-up scheduling and tracking.

    If session is provided, uses database persistence.
    Otherwise, uses in-memory storage (for tests).
    """

    def __init__(
        self,
        outreach_generator: Optional[OutreachGenerator] = None,
        session: Optional[Session] = None,
        user_id: Optional[int] = None,
    ):
        self.outreach_generator = outreach_generator or OutreachGenerator()
        self.session = session
        self._user_id = user_id
        # In-memory fallback
        self._schedules: List[FollowUpScheduleData] = []
        self._reminders: List[FollowUpReminder] = []
        self._next_id = 1

    def schedule_followup(
        self,
        contact_id: int,
        contact_name: str,
        company: str,
        job_title: str,
        priority: FollowUpPriority = FollowUpPriority.MEDIUM,
        custom_interval: Optional[timedelta] = None,
        notes: Optional[str] = None,
        outreach_type: OutreachType = OutreachType.FOLLOW_UP,
    ) -> Any:
        """Schedule a follow-up message."""
        interval = custom_interval or DEFAULT_INTERVALS.get(priority, timedelta(days=7))
        scheduled_date = datetime.now(timezone.utc) + interval

        if self.session:
            return self._save_to_db(
                contact_id,
                contact_name,
                company,
                job_title,
                priority,
                scheduled_date,
                notes,
                outreach_type,
            )
        else:
            return self._save_in_memory(
                contact_id,
                contact_name,
                company,
                job_title,
                priority,
                scheduled_date,
                notes,
                outreach_type,
            )

    def get_pending_followups(self, before: Optional[datetime] = None) -> List[Any]:
        """Get all pending follow-ups."""
        if self.session:
            return self._get_pending_from_db(before)
        else:
            pending = [s for s in self._schedules if s.status == FollowUpStatus.PENDING]
            if before:
                pending = [s for s in pending if s.scheduled_date <= before]
            return sorted(pending, key=lambda s: s.scheduled_date)

    def get_overdue_followups(self) -> List[Any]:
        """Get all overdue follow-ups."""
        now = datetime.now(timezone.utc)
        if self.session:
            from ..models.networking import FollowUpSchedule as FollowUpModel

            result = self.session.execute(
                select(FollowUpModel).where(
                    FollowUpModel.status == "pending",
                    FollowUpModel.scheduled_date < now,
                )
            )
            return list(result.scalars().all())
        else:
            return [s for s in self._schedules if s.status == FollowUpStatus.PENDING and s.scheduled_date < now]

    def mark_sent(self, schedule_id: int) -> Optional[Any]:
        """Mark a follow-up as sent."""
        if self.session:
            from ..models.networking import FollowUpSchedule as FollowUpModel

            schedule = self.session.get(FollowUpModel, schedule_id)
            if schedule:
                schedule.status = "sent"
                schedule.sent_at = datetime.now(timezone.utc)
                self.session.flush()
                return schedule
            return None
        else:
            for schedule in self._schedules:
                if schedule.id == schedule_id:
                    schedule.status = FollowUpStatus.SENT
                    schedule.sent_at = datetime.now(timezone.utc)
                    return schedule
            return None

    def mark_completed(self, schedule_id: int) -> Optional[Any]:
        """Mark a follow-up as completed."""
        if self.session:
            from ..models.networking import FollowUpSchedule as FollowUpModel

            schedule = self.session.get(FollowUpModel, schedule_id)
            if schedule:
                schedule.status = "completed"
                self.session.flush()
                return schedule
            return None
        else:
            for schedule in self._schedules:
                if schedule.id == schedule_id:
                    schedule.status = FollowUpStatus.COMPLETED
                    return schedule
            return None

    def skip_followup(self, schedule_id: int) -> Optional[Any]:
        """Skip a follow-up."""
        if self.session:
            from ..models.networking import FollowUpSchedule as FollowUpModel

            schedule = self.session.get(FollowUpModel, schedule_id)
            if schedule:
                schedule.status = "skipped"
                self.session.flush()
                return schedule
            return None
        else:
            for schedule in self._schedules:
                if schedule.id == schedule_id:
                    schedule.status = FollowUpStatus.SKIPPED
                    return schedule
            return None

    def get_followup_history(self, contact_id: Optional[int] = None) -> List[Any]:
        """Get follow-up history."""
        if self.session:
            from ..models.networking import FollowUpSchedule as FollowUpModel

            query = select(FollowUpModel)
            if contact_id is not None:
                query = query.where(FollowUpModel.contact_id == contact_id)
            result = self.session.execute(query)
            return list(result.scalars().all())
        else:
            if contact_id is not None:
                return [s for s in self._schedules if s.contact_id == contact_id]
            return list(self._schedules)

    def generate_followup_message(self, schedule: Any, user_name: str = "Applicant") -> str:
        """Generate a follow-up message for a schedule."""
        if hasattr(schedule, "outreach_type"):
            outreach_type_str = schedule.outreach_type
            if isinstance(outreach_type_str, str):
                try:
                    outreach_type = OutreachType(outreach_type_str)
                except ValueError:
                    outreach_type = OutreachType.FOLLOW_UP
            else:
                outreach_type = outreach_type_str
        else:
            outreach_type = OutreachType.FOLLOW_UP

        context = OutreachContext(
            outreach_type=outreach_type,
            contact_name=getattr(schedule, "contact_name", ""),
            company=getattr(schedule, "company", ""),
            job_title=getattr(schedule, "job_title", ""),
            user_name=user_name,
            notes=getattr(schedule, "notes", None),
        )

        message = self.outreach_generator.generate(context)
        return message.body

    def get_stats(self) -> Dict[str, Any]:
        """Get follow-up statistics."""
        if self.session:
            from ..models.networking import FollowUpSchedule as FollowUpModel

            total = self.session.execute(select(func.count(FollowUpModel.id))).scalar() or 0
            pending = (
                self.session.execute(
                    select(func.count(FollowUpModel.id)).where(FollowUpModel.status == "pending")
                ).scalar()
                or 0
            )
            sent = (
                self.session.execute(
                    select(func.count(FollowUpModel.id)).where(FollowUpModel.status == "sent")
                ).scalar()
                or 0
            )
            completed = (
                self.session.execute(
                    select(func.count(FollowUpModel.id)).where(FollowUpModel.status == "completed")
                ).scalar()
                or 0
            )
            overdue = len(self.get_overdue_followups())
        else:
            total = len(self._schedules)
            pending = sum(1 for s in self._schedules if s.status == FollowUpStatus.PENDING)
            sent = sum(1 for s in self._schedules if s.status == FollowUpStatus.SENT)
            completed = sum(1 for s in self._schedules if s.status == FollowUpStatus.COMPLETED)
            overdue = len(self.get_overdue_followups())

        return {
            "total": total,
            "pending": pending,
            "sent": sent,
            "completed": completed,
            "overdue": overdue,
            "completion_rate": completed / total if total > 0 else 0,
        }

    def get_pending_reminders(self) -> List[FollowUpReminder]:
        """Get all pending reminders."""
        now = datetime.now(timezone.utc)
        return [r for r in self._reminders if not r.sent and r.remind_at <= now]

    def _save_to_db(
        self,
        contact_id,
        contact_name,
        company,
        job_title,
        priority,
        scheduled_date,
        notes,
        outreach_type,
    ):
        """Save follow-up to database."""
        from ..models.networking import FollowUpSchedule as FollowUpModel

        schedule = FollowUpModel(
            user_id=self._user_id,
            contact_id=contact_id,
            contact_name=contact_name,
            company=company,
            job_title=job_title,
            outreach_type=outreach_type.value if isinstance(outreach_type, Enum) else outreach_type,
            scheduled_date=scheduled_date,
            priority=priority.value if isinstance(priority, Enum) else priority,
            status="pending",
            notes=notes,
        )
        self.session.add(schedule)
        self.session.flush()
        return schedule

    def _save_in_memory(
        self,
        contact_id,
        contact_name,
        company,
        job_title,
        priority,
        scheduled_date,
        notes,
        outreach_type,
    ):
        """Save follow-up to in-memory list."""
        schedule = FollowUpScheduleData(
            id=self._next_id,
            contact_id=contact_id,
            contact_name=contact_name,
            company=company,
            job_title=job_title,
            outreach_type=outreach_type,
            scheduled_date=scheduled_date,
            priority=priority,
            status=FollowUpStatus.PENDING,
            notes=notes,
        )
        self._schedules.append(schedule)
        self._next_id += 1
        self._create_reminders(schedule)
        return schedule

    def _get_pending_from_db(self, before):
        """Get pending follow-ups from database."""
        from ..models.networking import FollowUpSchedule as FollowUpModel

        query = select(FollowUpModel).where(FollowUpModel.status == "pending")
        if before:
            query = query.where(FollowUpModel.scheduled_date <= before)
        query = query.order_by(FollowUpModel.scheduled_date)
        result = self.session.execute(query)
        return list(result.scalars().all())

    def _create_reminders(self, schedule) -> None:
        """Create reminders for a follow-up schedule."""
        reminder_times = [timedelta(days=1), timedelta(hours=2)]
        for delta in reminder_times:
            remind_at = schedule.scheduled_date - delta
            if remind_at > datetime.now(timezone.utc):
                reminder = FollowUpReminder(
                    schedule_id=schedule.id,
                    remind_at=remind_at,
                    message=f"Follow up with {schedule.contact_name} at {schedule.company}",
                )
                self._reminders.append(reminder)
