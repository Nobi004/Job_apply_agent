"""Tests for Phase 7.4/7.5 — Document management + Approval API endpoints."""
import os
os.environ["TESTING"] = "1"

import pytest
from src.db import init_models, create_session
from src.models.application import Application, ApplicationStatus
from src.repositories.application_repo import ApplicationRepository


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
    for jid in (100, 101, 200, 201, 202):
        session.add(Job(id=jid, title="T", company_name="C", url=f"http://fix/{jid}", source="test"))
    session.commit()
    yield session
    session.close()


class TestDocumentAPI:
    def test_add_and_get_documents(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=100)
        db_session.commit()

        doc = repo.add_document(app.id, "resume", "/data/resumes/test.pdf", 85, "GENERATED")
        doc2 = repo.add_document(app.id, "cover_letter", "/data/cls/test.pdf", 70, "GENERATED")
        db_session.commit()

        docs = repo.get_documents(app.id)
        assert len(docs) == 2
        doc_types = {d.doc_type for d in docs}
        assert "resume" in doc_types
        assert "cover_letter" in doc_types

    def test_document_quality_score(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=101)
        db_session.commit()

        doc = repo.add_document(app.id, "resume", "/data/test.pdf", 90, "VERIFIED")
        db_session.commit()

        docs = repo.get_documents(app.id)
        assert docs[0].quality_score == 90
        assert docs[0].truth_level == "VERIFIED"


class TestApprovalFlow:
    def test_full_approval_flow(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=200, status=ApplicationStatus.QUALIFIED)
        db_session.commit()

        # PREPARED → WAITING_FOR_REVIEW
        repo.transition(app.id, ApplicationStatus.PREPARED, "system", "Package ready")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system", "Awaiting review")
        db_session.commit()

        # WAITING_FOR_REVIEW → APPROVED
        repo.transition(app.id, ApplicationStatus.APPROVED, "user_action", "Approved")
        db_session.commit()

        app = repo.get_by_id(app.id)
        assert app.status == ApplicationStatus.APPROVED

        # APPROVED → SUBMITTED
        repo.transition(app.id, ApplicationStatus.SUBMITTED, "user_action", "Submitted")
        db_session.commit()

        app = repo.get_by_id(app.id)
        assert app.status == ApplicationStatus.SUBMITTED

        # SUBMITTED → VERIFIED
        repo.transition(app.id, ApplicationStatus.VERIFIED, "system", "Confirmed")
        db_session.commit()

        app = repo.get_by_id(app.id)
        assert app.status == ApplicationStatus.VERIFIED

    def test_reject_from_waiting(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=201, status=ApplicationStatus.QUALIFIED)
        db_session.commit()

        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system")
        db_session.commit()

        repo.transition(app.id, ApplicationStatus.REJECTED, "user_action", "Not interested")
        db_session.commit()

        app = repo.get_by_id(app.id)
        assert app.status == ApplicationStatus.REJECTED

    def test_events_track_full_flow(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=202, status=ApplicationStatus.QUALIFIED)
        db_session.commit()

        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system")
        repo.transition(app.id, ApplicationStatus.APPROVED, "user_action")
        repo.transition(app.id, ApplicationStatus.SUBMITTED, "user_action")
        db_session.commit()

        events = repo.get_events(app.id)
        to_statuses = [e.to_status for e in events]
        assert "prepared" in to_statuses
        assert "waiting_for_review" in to_statuses
        assert "approved" in to_statuses
        assert "submitted" in to_statuses
