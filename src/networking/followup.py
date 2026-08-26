"""Follow-up engine for scheduling and tracking follow-up messages.

Manages follow-up schedules, reminders, and automated message generation
for maintaining relationships with recruiters and hiring managers.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

from .outreach import OutreachGenerator, OutreachContext, OutreachType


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


@dataclass
class FollowUpSchedule:
    """A scheduled follow-up."""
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


class FollowUpEngine:
    """Manages follow-up scheduling and tracking."""

    DEFAULT_INTERVALS = {
        FollowUpPriority.LOW: timedelta(days=14),
        FollowUpPriority.MEDIUM: timedelta(days=7),
        FollowUpPriority.HIGH: timedelta(days=3),
        FollowUpPriority.URGENT: timedelta(days=1),
    }

    def __init__(self, outreach_generator: Optional[OutreachGenerator] = None):
        self.outreach_generator = outreach_generator or OutreachGenerator()
        self._schedules: List[FollowUpSchedule] = []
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
    ) -> FollowUpSchedule:
        """Schedule a follow-up message.

        Args:
            contact_id: ID of the contact.
            contact_name: Name of the contact.
            company: Company name.
            job_title: Job title.
            priority: Follow-up priority.
            custom_interval: Custom interval (overrides priority default).
            notes: Additional notes.
            outreach_type: Type of outreach for the follow-up.

        Returns:
            The created FollowUpSchedule.
        """
        interval = custom_interval or self.DEFAULT_INTERVALS.get(
            priority, timedelta(days=7)
        )

        schedule = FollowUpSchedule(
            id=self._next_id,
            contact_id=contact_id,
            contact_name=contact_name,
            company=company,
            job_title=job_title,
            outreach_type=outreach_type,
            scheduled_date=datetime.utcnow() + interval,
            priority=priority,
            status=FollowUpStatus.PENDING,
            notes=notes,
        )

        self._schedules.append(schedule)
        self._next_id += 1

        self._create_reminders(schedule)

        return schedule

    def get_pending_followups(
        self, before: Optional[datetime] = None
    ) -> List[FollowUpSchedule]:
        """Get all pending follow-ups, optionally filtered by date.

        Args:
            before: Only return follow-ups scheduled before this date.

        Returns:
            List of pending follow-up schedules.
        """
        pending = [s for s in self._schedules if s.status == FollowUpStatus.PENDING]
        if before:
            pending = [s for s in pending if s.scheduled_date <= before]
        return sorted(pending, key=lambda s: s.scheduled_date)

    def get_overdue_followups(self) -> List[FollowUpSchedule]:
        """Get all overdue follow-ups."""
        now = datetime.utcnow()
        return [
            s for s in self._schedules
            if s.status == FollowUpStatus.PENDING and s.scheduled_date < now
        ]

    def mark_sent(self, schedule_id: int) -> Optional[FollowUpSchedule]:
        """Mark a follow-up as sent."""
        for schedule in self._schedules:
            if schedule.id == schedule_id:
                schedule.status = FollowUpStatus.SENT
                schedule.sent_at = datetime.utcnow()
                return schedule
        return None

    def mark_completed(self, schedule_id: int) -> Optional[FollowUpSchedule]:
        """Mark a follow-up as completed."""
        for schedule in self._schedules:
            if schedule.id == schedule_id:
                schedule.status = FollowUpStatus.COMPLETED
                return schedule
        return None

    def skip_followup(self, schedule_id: int) -> Optional[FollowUpSchedule]:
        """Skip a follow-up."""
        for schedule in self._schedules:
            if schedule.id == schedule_id:
                schedule.status = FollowUpStatus.SKIPPED
                return schedule
        return None

    def get_followup_history(
        self, contact_id: Optional[int] = None
    ) -> List[FollowUpSchedule]:
        """Get follow-up history, optionally filtered by contact."""
        if contact_id is not None:
            return [
                s for s in self._schedules
                if s.contact_id == contact_id
            ]
        return list(self._schedules)

    def generate_followup_message(
        self, schedule: FollowUpSchedule, user_name: str = "Applicant"
    ) -> str:
        """Generate a follow-up message for a schedule.

        Args:
            schedule: The follow-up schedule.
            user_name: The user's name.

        Returns:
            Generated follow-up message.
        """
        context = OutreachContext(
            outreach_type=schedule.outreach_type,
            contact_name=schedule.contact_name,
            company=schedule.company,
            job_title=schedule.job_title,
            user_name=user_name,
            notes=schedule.notes,
        )

        message = self.outreach_generator.generate(context)
        return message.body

    def get_stats(self) -> Dict[str, Any]:
        """Get follow-up statistics."""
        total = len(self._schedules)
        pending = sum(
            1 for s in self._schedules if s.status == FollowUpStatus.PENDING
        )
        sent = sum(
            1 for s in self._schedules if s.status == FollowUpStatus.SENT
        )
        completed = sum(
            1 for s in self._schedules if s.status == FollowUpStatus.COMPLETED
        )
        overdue = len(self.get_overdue_followups())

        return {
            "total": total,
            "pending": pending,
            "sent": sent,
            "completed": completed,
            "overdue": overdue,
            "completion_rate": completed / total if total > 0 else 0,
        }

    def _create_reminders(self, schedule: FollowUpSchedule) -> None:
        """Create reminders for a follow-up schedule."""
        reminder_times = [
            timedelta(days=1),
            timedelta(hours=2),
        ]

        for delta in reminder_times:
            remind_at = schedule.scheduled_date - delta
            if remind_at > datetime.utcnow():
                reminder = FollowUpReminder(
                    schedule_id=schedule.id,
                    remind_at=remind_at,
                    message=f"Follow up with {schedule.contact_name} at {schedule.company}",
                )
                self._reminders.append(reminder)

    def get_pending_reminders(self) -> List[FollowUpReminder]:
        """Get all pending reminders."""
        now = datetime.utcnow()
        return [
            r for r in self._reminders
            if not r.sent and r.remind_at <= now
        ]
