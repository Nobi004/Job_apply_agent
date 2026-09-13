"""Application repository — manages application lifecycle with state machine."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models.application import (
    Application,
    ApplicationDocument,
    ApplicationEvent,
    ApplicationStatus,
)

# Valid state transitions
VALID_TRANSITIONS = {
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
}


class ApplicationRepository:
    """CRUD and state management for Application model."""

    def __init__(self, session: Session):
        self.session = session

    def create(
        self,
        job_id: int,
        user_id: int,
        status: ApplicationStatus = ApplicationStatus.DISCOVERED,
        resume_path: str = "",
        cover_letter_path: str = "",
        quality_score: int = 0,
        notes: str = "",
    ) -> Application:
        """Create a new application record."""
        app = Application(
            job_id=job_id,
            user_id=user_id,
            status=status,
            resume_path=resume_path,
            cover_letter_path=cover_letter_path,
            quality_score=quality_score,
            notes=notes,
        )
        self.session.add(app)
        self.session.flush()

        self._add_event(app.id, None, status.value, "system", "Application created")
        return app

    def get_by_id(self, app_id: int, user_id: int = None) -> Optional[Application]:
        """Get application by ID, optionally scoped to user."""
        app = self.session.get(Application, app_id)
        if app and user_id is not None and app.user_id != user_id:
            return None
        return app

    def get_by_job_id(self, job_id: int, user_id: int = None) -> Optional[Application]:
        """Get application by job ID, optionally scoped to user."""
        query = select(Application).where(Application.job_id == job_id)
        if user_id is not None:
            query = query.where(Application.user_id == user_id)
        result = self.session.execute(query)
        return result.scalar_one_or_none()

    def get_all(self, user_id: int = None) -> List[Application]:
        """Get all applications, optionally scoped to user."""
        query = select(Application)
        if user_id is not None:
            query = query.where(Application.user_id == user_id)
        result = self.session.execute(query.order_by(Application.created_at.desc()))
        return list(result.scalars().all())

    def get_by_status(self, status: ApplicationStatus, user_id: int = None) -> List[Application]:
        """Get applications by status, optionally scoped to user."""
        query = select(Application).where(Application.status == status)
        if user_id is not None:
            query = query.where(Application.user_id == user_id)
        result = self.session.execute(query.order_by(Application.created_at.desc()))
        return list(result.scalars().all())

    def count_by_user(self, user_id: int) -> int:
        """Count applications for a user."""
        return (
            self.session.execute(select(func.count(Application.id)).where(Application.user_id == user_id)).scalar() or 0
        )

    def transition(
        self,
        app_id: int,
        new_status: ApplicationStatus,
        trigger: str = "user_action",
        details: str = "",
    ) -> Optional[Application]:
        """Transition application to new status with validation."""
        app = self.get_by_id(app_id)
        if not app:
            return None

        current_status = app.status
        allowed = VALID_TRANSITIONS.get(current_status, set())

        if new_status not in allowed:
            raise ValueError(
                f"Invalid transition: {current_status.value} -> {new_status.value}. "
                f"Allowed: {[s.value for s in allowed]}"
            )

        old_status = current_status.value
        app.status = new_status
        app.updated_at = datetime.now(timezone.utc)

        if new_status == ApplicationStatus.APPLIED:
            app.applied_at = datetime.now(timezone.utc)
        elif new_status == ApplicationStatus.INTERVIEW:
            app.interview_at = datetime.now(timezone.utc)
        elif new_status == ApplicationStatus.OFFER:
            app.offer_at = datetime.now(timezone.utc)

        self._add_event(app_id, old_status, new_status.value, trigger, details)
        self.session.flush()
        return app

    def add_document(
        self,
        app_id: int,
        doc_type: str,
        file_path: str,
        quality_score: int = 0,
        truth_level: str = "GENERATED",
        source_resume_id: int = None,  # type: ignore[assignment]
    ) -> ApplicationDocument:
        """Add a document to an application."""
        doc = ApplicationDocument(
            application_id=app_id,
            doc_type=doc_type,
            file_path=file_path,
            quality_score=quality_score,
            truth_level=truth_level,
            source_resume_id=source_resume_id,
        )
        self.session.add(doc)
        self.session.flush()
        return doc

    def get_documents(self, app_id: int) -> List[ApplicationDocument]:
        """Get all documents for an application."""
        result = self.session.execute(
            select(ApplicationDocument)
            .where(ApplicationDocument.application_id == app_id)
            .order_by(ApplicationDocument.created_at.desc())
        )
        return list(result.scalars().all())

    def get_events(self, app_id: int) -> List[ApplicationEvent]:
        """Get audit trail for an application."""
        result = self.session.execute(
            select(ApplicationEvent)
            .where(ApplicationEvent.application_id == app_id)
            .order_by(ApplicationEvent.created_at.asc())
        )
        return list(result.scalars().all())

    def get_stats(self, user_id: int = None) -> Dict[str, int]:
        """Get application statistics by status, optionally scoped to user."""
        stats = {}
        for status in ApplicationStatus:
            query = select(func.count(Application.id)).where(Application.status == status)
            if user_id is not None:
                query = query.where(Application.user_id == user_id)
            stats[status.value] = self.session.execute(query).scalar() or 0
        stats["total"] = sum(stats.values())
        return stats

    def _add_event(
        self,
        app_id: int,
        from_status: Optional[str],
        to_status: str,
        trigger: str,
        details: str,
    ) -> ApplicationEvent:
        """Record a state change event."""
        event = ApplicationEvent(
            application_id=app_id,
            from_status=from_status,
            to_status=to_status,
            trigger=trigger,
            details=details,
        )
        self.session.add(event)
        return event
