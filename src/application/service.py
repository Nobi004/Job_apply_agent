"""Application Service — orchestrates application lifecycle.

Replaces direct ORM manipulation in main.py with a clean service layer.
Handles: create, generate_package, transition, approve, submit, verify.
"""

import logging
from typing import Any, Dict, List, Optional

from ..events.triggers import Events, event_bus
from ..intelligence.application_package import ApplicationPackage
from ..intelligence.package_assembler import PackageAssembler
from ..models.application import Application, ApplicationStatus
from ..repositories.application_repo import ApplicationRepository

logger = logging.getLogger(__name__)


class ApplicationService:
    """Orchestrates application lifecycle from creation to submission."""

    def __init__(
        self,
        session,
        candidate_id: int | None = None,
        user_id: int = 1,
    ):
        import warnings

        if candidate_id is None:
            # Tests use single-user DB; prod callers must pass explicit IDs.
            warnings.warn("ApplicationService candidate_id not provided", UserWarning, stacklevel=2)
        self._session = session
        self._candidate_id = candidate_id
        self._user_id = user_id
        self._repo = ApplicationRepository(session)

    def create_application(
        self,
        job_id: int,
        status: ApplicationStatus = ApplicationStatus.QUALIFIED,
        notes: str = "",
        user_id: Optional[int] = None,
    ) -> Application:
        """Create a new application record.

        Checks for duplicate by job_id before creating.
        """
        existing = self._repo.get_by_job_id(job_id, user_id=user_id or self._user_id)
        if existing:
            logger.info("Application already exists for job %d (status: %s)", job_id, existing.status.value)
            return existing

        app = self._repo.create(
            job_id=job_id,
            status=status,
            notes=notes,
            user_id=user_id or self._user_id,
        )
        from ..admin.outbox import publish

        publish(
            self._session,
            f"app:{app.id}:created",
            "application.created",
            {"application_id": app.id, "job_id": job_id, "status": status.value},
        )
        self._session.commit()

        event_bus.emit(
            Events.APPLICATION_CREATED,
            data={"application_id": app.id, "job_id": job_id, "status": status.value},
            source="ApplicationService",
        )

        return app

    def generate_package(
        self,
        application_id: int,
        job: Dict[str, Any],
        match_report: Optional[Dict[str, Any]] = None,
        evidence_mapping: Optional[Dict[str, Any]] = None,
        evidence_summary: Optional[Dict[str, Any]] = None,
        candidate_profile: Optional[Dict[str, Any]] = None,
        candidate_skills: Optional[List[str]] = None,
        preferences: Optional[Dict[str, Any]] = None,
    ) -> ApplicationPackage:
        """Generate application package and update application record.

        Creates the package via PackageAssembler, persists documents,
        and transitions to WAITING_FOR_REVIEW.
        """
        from ..admin.pauses import require_unpaused_strict

        require_unpaused_strict(self._session, "generation")
        app = self._repo.get_by_id(application_id, user_id=self._user_id)
        if not app:
            raise ValueError(f"Application {application_id} not found")

        # Build candidate data if not provided
        if candidate_profile is None or candidate_skills is None:
            from ..repositories.candidate_repo import CandidateRepository

            cand_repo = CandidateRepository(self._session)
            cid = self._candidate_id
            if cid is None:
                # Resolve candidate from user when not explicitly passed (tests/single-user).
                try:
                    from ..models.candidate import CandidateProfile

                    row = (
                        self._session.query(CandidateProfile).filter(CandidateProfile.user_id == self._user_id).first()
                    )
                    cid = row.id if row else self._user_id
                except Exception:
                    cid = self._user_id
            profile, skills = cand_repo.build_scoring_profile(cid)
            if candidate_profile is None:
                candidate_profile = profile
            if candidate_skills is None:
                candidate_skills = skills

        if preferences is None:
            from ..repositories.candidate_repo import CandidateRepository

            cand_repo = CandidateRepository(self._session)
            cid2 = self._candidate_id
            if cid2 is None:
                try:
                    from ..models.candidate import CandidateProfile

                    row = (
                        self._session.query(CandidateProfile).filter(CandidateProfile.user_id == self._user_id).first()
                    )
                    cid2 = row.id if row else self._user_id
                except Exception:
                    cid2 = self._user_id
            prefs = cand_repo.get_preferences(cid2)
            preferences = {}
            if prefs:
                preferences = {
                    "requires_sponsorship": prefs.requires_sponsorship,
                    "remote_only": prefs.remote_only,
                    "min_salary": prefs.min_salary,
                    "excluded_companies": prefs.excluded_companies,
                }

        # Assemble package
        assembler = PackageAssembler(
            candidate_profile=candidate_profile,
            candidate_skills=candidate_skills,
            preferences=preferences,
        )

        package = assembler.assemble(
            job=job,
            match_report=match_report,
            evidence_mapping=evidence_mapping,
            evidence_summary=evidence_summary,
        )

        # Persist documents via repository
        if package.resume_path:
            self._repo.add_document(
                application_id,
                doc_type="resume",
                file_path=package.resume_path,
                quality_score=int(package.quality_score),
                truth_level="GENERATED",
            )
            app.resume_path = package.resume_path

        if package.cover_letter_path:
            self._repo.add_document(
                application_id,
                doc_type="cover_letter",
                file_path=package.cover_letter_path,
                quality_score=int(package.quality_score),
                truth_level="GENERATED",
            )
            app.cover_letter_path = package.cover_letter_path

        # Update application
        app.resume_version = package.resume_variant
        app.quality_score = int(package.quality_score)
        app.notes = f"Package: {package.status}, Quality: {package.quality_score:.0f}"

        # Transition to WAITING_FOR_REVIEW
        try:
            self._repo.transition(
                application_id,
                ApplicationStatus.WAITING_FOR_REVIEW,
                trigger="agent_action",
                details=f"Package assembled (quality: {package.quality_score:.0f})",
            )
        except ValueError as e:
            logger.warning("Could not transition to WAITING_FOR_REVIEW: %s", e)

        self._session.commit()
        return package

    def approve(
        self,
        application_id: int,
        notes: str = "",
    ) -> Application:
        """User approves the application package."""
        from ..admin.outbox import publish

        app = self._repo.transition(
            application_id,
            ApplicationStatus.APPROVED,
            trigger="user_action",
            details=notes or "User approved application package",
        )
        if app:
            publish(
                self._session,
                f"app:{application_id}:approved",
                "application.approved",
                {"application_id": application_id, "job_id": app.job_id},
            )
            self._session.commit()
            event_bus.emit(
                Events.APPLICATION_APPROVED,
                data={"application_id": application_id, "job_id": app.job_id},
                source="ApplicationService",
            )
        return app

    def submit(
        self,
        application_id: int,
        notes: str = "",
    ) -> Application:
        """Mark application as submitted."""
        from ..admin.pauses import require_unpaused_strict

        require_unpaused_strict(self._session, "submissions")
        app = self._repo.transition(
            application_id,
            ApplicationStatus.SUBMITTED,
            trigger="user_action",
            details=notes or "Application submitted",
        )
        if app:
            from ..admin.outbox import publish

            publish(
                self._session,
                f"app:{application_id}:submitted",
                "application.submitted",
                {"application_id": application_id, "job_id": app.job_id},
            )
            self._session.commit()
            event_bus.emit(
                Events.APPLICATION_SUBMITTED,
                data={"application_id": application_id, "job_id": app.job_id},
                source="ApplicationService",
            )
        return app

    def verify(
        self,
        application_id: int,
        notes: str = "",
    ) -> Application:
        """Verify submission was received."""
        app = self._repo.transition(
            application_id,
            ApplicationStatus.VERIFIED,
            trigger="system",
            details=notes or "Submission verified",
        )
        if app:
            self._session.commit()
        return app

    def reject(
        self,
        application_id: int,
        reason: str = "",
    ) -> Application:
        """Reject/withdraw application."""
        app = self._repo.get_by_id(application_id)
        if not app:
            return None

        # Try REJECTED first, fall back to WITHDRAWN
        try:
            app = self._repo.transition(
                application_id,
                ApplicationStatus.REJECTED,
                trigger="user_action",
                details=reason or "Application rejected",
            )
        except ValueError:
            app = self._repo.transition(
                application_id,
                ApplicationStatus.WITHDRAWN,
                trigger="user_action",
                details=reason or "Application withdrawn",
            )

        if app:
            self._session.commit()
            event_bus.emit(
                Events.APPLICATION_REJECTED,
                data={"application_id": application_id, "job_id": app.job_id, "reason": reason},
                source="ApplicationService",
            )
        return app

    def get_application(self, application_id: int) -> Optional[Application]:
        """Get application by ID (user-scoped)."""
        return self._repo.get_by_id(application_id, user_id=self._user_id)

    def get_package_data(self, application_id: int) -> Optional[Dict[str, Any]]:
        """Get package data for an application (user-scoped)."""
        app = self._repo.get_by_id(application_id, user_id=self._user_id)
        if not app:
            return None

        documents = self._repo.get_documents(application_id)
        events = self._repo.get_events(application_id)

        return {
            "application_id": app.id,
            "job_id": app.job_id,
            "status": app.status.value,
            "resume_path": app.resume_path,
            "cover_letter_path": app.cover_letter_path,
            "resume_version": app.resume_version,
            "quality_score": app.quality_score,
            "documents": [
                {
                    "doc_type": d.doc_type,
                    "file_path": d.file_path,
                    "quality_score": d.quality_score,
                    "truth_level": d.truth_level,
                }
                for d in documents
            ],
            "events": [
                {
                    "from_status": e.from_status,
                    "to_status": e.to_status,
                    "trigger": e.trigger,
                    "details": e.details,
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in events
            ],
            "created_at": app.created_at.isoformat() if app.created_at else None,
            "updated_at": app.updated_at.isoformat() if app.updated_at else None,
        }

    def list_applications(
        self,
        status: Optional[ApplicationStatus] = None,
    ) -> List[Application]:
        """List applications, optionally filtered by status (user-scoped)."""
        if status:
            return self._repo.get_by_status(status, user_id=self._user_id)
        return self._repo.get_all(user_id=self._user_id)
