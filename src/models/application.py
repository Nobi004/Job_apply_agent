import enum
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Text,
)
from sqlalchemy.orm import relationship, validates

from .base import Base


class ApplicationStatus(enum.Enum):
    """Application lifecycle states."""

    DISCOVERED = "discovered"
    QUALIFIED = "qualified"
    SHORTLISTED = "shortlisted"
    PREPARED = "prepared"
    READY_TO_APPLY = "ready_to_apply"
    WAITING_FOR_REVIEW = "waiting_for_review"
    APPROVED = "approved"
    APPLIED = "applied"
    SUBMITTED = "submitted"
    VERIFIED = "verified"
    SCREENING = "screening"
    INTERVIEW = "interview"
    TECHNICAL = "technical"
    FINAL = "final"
    OFFER = "offer"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class ApplicationTrigger(enum.Enum):
    """Type-safe triggers for application state changes."""

    USER_ACTION = "user_action"
    AGENT_ACTION = "agent_action"
    SYSTEM = "system"


# Allowed state transitions (from_status → set of valid to_status)
# Kept in sync with repositories/application_repo.py VALID_TRANSITIONS
_VALID_TRANSITIONS: dict[ApplicationStatus, set[ApplicationStatus]] = {
    ApplicationStatus.DISCOVERED: {ApplicationStatus.QUALIFIED, ApplicationStatus.REJECTED},
    ApplicationStatus.QUALIFIED: {
        ApplicationStatus.SHORTLISTED,
        ApplicationStatus.PREPARED,
        ApplicationStatus.REJECTED,
    },
    ApplicationStatus.SHORTLISTED: {ApplicationStatus.PREPARED, ApplicationStatus.REJECTED},
    ApplicationStatus.PREPARED: {
        ApplicationStatus.READY_TO_APPLY,
        ApplicationStatus.WAITING_FOR_REVIEW,
        ApplicationStatus.REJECTED,
    },
    ApplicationStatus.READY_TO_APPLY: {
        ApplicationStatus.APPLIED,
        ApplicationStatus.REJECTED,
        ApplicationStatus.WITHDRAWN,
    },
    ApplicationStatus.WAITING_FOR_REVIEW: {
        ApplicationStatus.APPROVED,
        ApplicationStatus.REJECTED,
        ApplicationStatus.WITHDRAWN,
    },
    ApplicationStatus.APPROVED: {ApplicationStatus.SUBMITTED, ApplicationStatus.WITHDRAWN},
    ApplicationStatus.APPLIED: {
        ApplicationStatus.SUBMITTED,
        ApplicationStatus.SCREENING,
        ApplicationStatus.REJECTED,
        ApplicationStatus.WITHDRAWN,
    },
    ApplicationStatus.SUBMITTED: {ApplicationStatus.VERIFIED, ApplicationStatus.SCREENING, ApplicationStatus.REJECTED},
    ApplicationStatus.VERIFIED: {ApplicationStatus.SCREENING, ApplicationStatus.INTERVIEW, ApplicationStatus.REJECTED},
    ApplicationStatus.SCREENING: {ApplicationStatus.INTERVIEW, ApplicationStatus.REJECTED},
    ApplicationStatus.INTERVIEW: {ApplicationStatus.TECHNICAL, ApplicationStatus.FINAL, ApplicationStatus.REJECTED},
    ApplicationStatus.TECHNICAL: {ApplicationStatus.FINAL, ApplicationStatus.REJECTED},
    ApplicationStatus.FINAL: {ApplicationStatus.OFFER, ApplicationStatus.REJECTED},
    ApplicationStatus.OFFER: {ApplicationStatus.ACCEPTED, ApplicationStatus.REJECTED, ApplicationStatus.WITHDRAWN},
    ApplicationStatus.ACCEPTED: set(),  # terminal
    ApplicationStatus.REJECTED: set(),  # terminal
    ApplicationStatus.WITHDRAWN: set(),  # terminal
}


class Application(Base):
    """Application tracking with full lifecycle."""

    __tablename__ = "applications_v2"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(Integer, ForeignKey("jobs_v2.id", ondelete="CASCADE"), nullable=False, index=True)
    source_resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    status: Any = Column(Enum(ApplicationStatus), default=ApplicationStatus.DISCOVERED, index=True)
    version = Column(Integer, default=0, nullable=False)  # Optimistic locking
    resume_path = Column(Text)
    cover_letter_path = Column(Text)
    resume_version = Column(Text)  # Which resume variant was used
    quality_score = Column(Integer)  # 0-100 application quality score
    notes = Column(Text)
    applied_at = Column(DateTime)
    response_at = Column(DateTime)
    interview_at = Column(DateTime)
    offer_at = Column(DateTime)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships (selectin avoids N+1 on list/detail views)
    job = relationship("Job", back_populates="applications", lazy="selectin")
    events = relationship(
        "ApplicationEvent", back_populates="application", cascade="all, delete-orphan", lazy="selectin"
    )
    documents = relationship(
        "ApplicationDocument", back_populates="application", cascade="all, delete-orphan", lazy="selectin"
    )

    @validates("status")
    def _validate_status_transition(self, key, new_status):
        """Validate state machine transitions on direct assignment."""
        old_status = getattr(self, key, None)
        if old_status is not None and old_status != new_status:
            valid = _VALID_TRANSITIONS.get(old_status, set())
            if new_status not in valid:
                raise ValueError(
                    f"Invalid transition: {old_status.value} → {new_status.value}. "
                    f"Valid transitions from {old_status.value}: "
                    f"{[s.value for s in valid] or '(terminal state)'}"
                )
        return new_status

    def transition(self, new_status: "ApplicationStatus", trigger: ApplicationTrigger, details: str = ""):
        """Perform a validated state transition and record an audit event.

        Increments version for optimistic locking. The caller must use
        session.flush() or commit() to persist, and should handle
        StaleDataError for version conflicts.
        """
        old_status = self.status
        valid = _VALID_TRANSITIONS.get(old_status, set())
        if new_status not in valid:
            raise ValueError(
                f"Invalid transition: {old_status.value} → {new_status.value}. "
                f"Valid: {[s.value for s in valid] or '(terminal state)'}"
            )
        self.status = new_status  # type: ignore[assignment]
        self.version = (self.version or 0) + 1  # type: ignore[assignment]
        self.updated_at = datetime.now(timezone.utc)  # type: ignore[assignment]
        event = ApplicationEvent(
            application_id=self.id,
            from_status=old_status.value if old_status else None,
            to_status=new_status.value,
            trigger=trigger.value,
            details=details,
        )
        self.events.append(event)
        return event


class ApplicationEvent(Base):
    """Audit trail for application state changes."""

    __tablename__ = "application_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    application_id = Column(Integer, ForeignKey("applications_v2.id", ondelete="CASCADE"), nullable=False)
    from_status = Column(Text)
    to_status = Column(Text, nullable=False)
    trigger = Column(Text)  # user_action, agent_action, system
    details = Column(Text)  # JSON details
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    application = relationship("Application", back_populates="events")


class ApplicationDocument(Base):
    """Documents generated for an application."""

    __tablename__ = "application_documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    application_id = Column(Integer, ForeignKey("applications_v2.id", ondelete="CASCADE"), nullable=False)
    doc_type = Column(Text, nullable=False)  # resume, cover_letter, recruiter_message
    file_path = Column(Text, nullable=False)
    source_resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    quality_score = Column(Integer)  # 0-100
    truth_level = Column(Text)  # VERIFIED, INFERRED, GENERATED
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    application = relationship("Application", back_populates="documents")
