"""Tests for Phase 7.1 — Status lifecycle fix."""
import os
os.environ["TESTING"] = "1"

import pytest
from src.db import init_models, create_session
from src.models.application import Application, ApplicationStatus
from src.repositories.application_repo import ApplicationRepository, VALID_TRANSITIONS


@pytest.fixture
def db_session():
    from src.auth import hash_password
    from src.models.base import Base
    from src.db import get_engine
    from src.models.job import Job
    from src.models.user import User
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = create_session()
    # FK-valid parents (enforced on SQLite like production PostgreSQL).
    session.add(User(id=1, email="fix@example.com", username="fixuser", hashed_password=hash_password("Password1234!x")))
    session.flush()
    for jid in (1, 2, 3):
        session.add(Job(id=jid, title="T", company_name="C", url=f"http://fix/{jid}", source="test"))
    session.commit()
    yield session
    session.close()


class TestNewStatuses:
    def test_waiting_for_review_exists(self):
        assert hasattr(ApplicationStatus, "WAITING_FOR_REVIEW")
        assert ApplicationStatus.WAITING_FOR_REVIEW.value == "waiting_for_review"

    def test_approved_exists(self):
        assert hasattr(ApplicationStatus, "APPROVED")
        assert ApplicationStatus.APPROVED.value == "approved"

    def test_submitted_exists(self):
        assert hasattr(ApplicationStatus, "SUBMITTED")
        assert ApplicationStatus.SUBMITTED.value == "submitted"

    def test_verified_exists(self):
        assert hasattr(ApplicationStatus, "VERIFIED")
        assert ApplicationStatus.VERIFIED.value == "verified"

    def test_all_statuses_count(self):
        assert len(ApplicationStatus) == 18


class TestNewTransitions:
    def test_prepared_to_waiting_for_review(self):
        allowed = VALID_TRANSITIONS[ApplicationStatus.PREPARED]
        assert ApplicationStatus.WAITING_FOR_REVIEW in allowed

    def test_waiting_for_review_to_approved(self):
        allowed = VALID_TRANSITIONS[ApplicationStatus.WAITING_FOR_REVIEW]
        assert ApplicationStatus.APPROVED in allowed

    def test_approved_to_submitted(self):
        allowed = VALID_TRANSITIONS[ApplicationStatus.APPROVED]
        assert ApplicationStatus.SUBMITTED in allowed

    def test_submitted_to_verified(self):
        allowed = VALID_TRANSITIONS[ApplicationStatus.SUBMITTED]
        assert ApplicationStatus.VERIFIED in allowed

    def test_verified_to_screening(self):
        allowed = VALID_TRANSITIONS[ApplicationStatus.VERIFIED]
        assert ApplicationStatus.SCREENING in allowed

    def test_waiting_for_review_can_reject(self):
        allowed = VALID_TRANSITIONS[ApplicationStatus.WAITING_FOR_REVIEW]
        assert ApplicationStatus.REJECTED in allowed

    def test_waiting_for_review_can_withdraw(self):
        allowed = VALID_TRANSITIONS[ApplicationStatus.WAITING_FOR_REVIEW]
        assert ApplicationStatus.WITHDRAWN in allowed

    def test_qualified可以直接_to_prepared(self):
        allowed = VALID_TRANSITIONS[ApplicationStatus.QUALIFIED]
        assert ApplicationStatus.PREPARED in allowed


class TestTransitionsInDB:
    def test_full_approval_flow(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=1, status=ApplicationStatus.QUALIFIED)
        db_session.commit()

        app = repo.transition(app.id, ApplicationStatus.PREPARED, "system", "Package generated")
        assert app.status == ApplicationStatus.PREPARED

        app = repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system", "Ready for review")
        assert app.status == ApplicationStatus.WAITING_FOR_REVIEW

        app = repo.transition(app.id, ApplicationStatus.APPROVED, "user_action", "User approved")
        assert app.status == ApplicationStatus.APPROVED

        app = repo.transition(app.id, ApplicationStatus.SUBMITTED, "user_action", "Submitted via ATS")
        assert app.status == ApplicationStatus.SUBMITTED

        app = repo.transition(app.id, ApplicationStatus.VERIFIED, "system", "Confirmed received")
        assert app.status == ApplicationStatus.VERIFIED

    def test_invalid_transition_raises(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=2, status=ApplicationStatus.QUALIFIED)
        db_session.commit()

        try:
            repo.transition(app.id, ApplicationStatus.SUBMITTED, "user_action")
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "Invalid transition" in str(e)

    def test_events_recorded_for_new_statuses(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=3, status=ApplicationStatus.QUALIFIED)
        db_session.commit()

        app = repo.transition(app.id, ApplicationStatus.PREPARED, "system", "Generated")
        app = repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system", "Ready")
        app = repo.transition(app.id, ApplicationStatus.APPROVED, "user_action", "Approved")

        events = repo.get_events(app.id)
        to_statuses = [e.to_status for e in events]
        assert "prepared" in to_statuses
        assert "waiting_for_review" in to_statuses
        assert "approved" in to_statuses
