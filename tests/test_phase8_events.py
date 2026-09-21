"""Tests for Phase 8.1 — Event bus wiring."""
import os
os.environ["TESTING"] = "1"

import pytest
from src.db import init_models, create_session
from src.models.application import ApplicationStatus
from src.application.service import ApplicationService
from src.events.triggers import event_bus, Events, Event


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
    for jid in range(1000, 1006):
        session.add(Job(id=jid, title="T", company_name="C", url=f"http://fix/{jid}", source="test"))
    session.commit()
    yield session
    session.close()


@pytest.fixture(autouse=True)
def clear_events():
    event_bus.clear_history()
    yield
    event_bus.clear_history()


class TestEventBusWiring:
    def test_create_emits_event(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=1000)
        db_session.commit()

        events = event_bus.get_history(Events.APPLICATION_CREATED)
        assert len(events) == 1
        assert events[0].data["application_id"] == app.id
        assert events[0].data["job_id"] == 1000

    def test_approve_emits_event(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=1001)
        db_session.commit()

        from src.repositories.application_repo import ApplicationRepository
        repo = ApplicationRepository(db_session)
        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system")
        db_session.commit()

        svc.approve(app.id)

        events = event_bus.get_history(Events.APPLICATION_APPROVED)
        assert len(events) == 1
        assert events[0].data["application_id"] == app.id

    def test_submit_emits_event(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=1002)
        db_session.commit()

        from src.repositories.application_repo import ApplicationRepository
        repo = ApplicationRepository(db_session)
        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system")
        repo.transition(app.id, ApplicationStatus.APPROVED, "user_action")
        db_session.commit()

        svc.submit(app.id)

        events = event_bus.get_history(Events.APPLICATION_SUBMITTED)
        assert len(events) == 1

    def test_reject_emits_event(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=1003)
        db_session.commit()

        svc.reject(app.id, reason="Not a fit")

        events = event_bus.get_history(Events.APPLICATION_REJECTED)
        assert len(events) == 1
        assert events[0].data["reason"] == "Not a fit"

    def test_event_source_is_service(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=1004)
        db_session.commit()

        events = event_bus.get_history()
        assert events[0].source == "ApplicationService"

    def test_event_timestamp_populated(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=1005)
        db_session.commit()

        events = event_bus.get_history()
        assert events[0].timestamp is not None
