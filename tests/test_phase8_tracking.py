"""Tests for Phase 8.2 — Tracking module."""
import os
os.environ["TESTING"] = "1"

import pytest
from src.db import init_models, create_session
from src.models.application import Application, ApplicationStatus
from src.models.outcome import Outcome
from src.repositories.application_repo import ApplicationRepository
from src.repositories.outcome_repo import OutcomeRepository
from src.tracking.analytics import TrackingAnalytics
from src.events.triggers import event_bus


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
    for jid in (800, 801, 802, 803, 804, 810, 820, 830):
        session.add(Job(id=jid, title="T", company_name="C", url=f"http://fix/{jid}", source="test"))
    session.commit()
    yield session
    session.close()


@pytest.fixture(autouse=True)
def clear_events():
    event_bus.clear_history()
    yield
    event_bus.clear_history()


class TestTrackingAnalytics:
    def test_lifecycle_summary_empty(self, db_session):
        ta = TrackingAnalytics(db_session)
        summary = ta.get_lifecycle_summary()
        assert summary["total_applications"] == 0
        assert summary["applied"] == 0

    def test_lifecycle_summary_with_apps(self, db_session):
        repo = ApplicationRepository(db_session)
        for i in range(5):
            repo.create(user_id=1, job_id=800 + i, status=ApplicationStatus.QUALIFIED)
        db_session.commit()

        ta = TrackingAnalytics(db_session)
        summary = ta.get_lifecycle_summary()
        assert summary["total_applications"] == 5

    def test_event_timeline(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=810, status=ApplicationStatus.QUALIFIED)
        db_session.commit()

        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system")
        db_session.commit()

        ta = TrackingAnalytics(db_session)
        timeline = ta.get_event_timeline(app.id)
        assert len(timeline) >= 2
        statuses = [e["to_status"] for e in timeline]
        assert "prepared" in statuses
        assert "waiting_for_review" in statuses

    def test_outcome_summary_empty(self, db_session):
        ta = TrackingAnalytics(db_session)
        summary = ta.get_outcome_summary()
        assert summary["total_outcomes"] == 0

    def test_outcome_summary_with_data(self, db_session):
        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(user_id=1, job_id=820, status=ApplicationStatus.VERIFIED)
        db_session.commit()

        outcome_repo = OutcomeRepository(db_session)
        outcome_repo.create(
            application_id=app.id,
            final_status="offer",
            response_time_days=14,
            interview_count=3,
            offer_salary=120000,
            user_id=1,
        )
        db_session.commit()

        ta = TrackingAnalytics(db_session)
        summary = ta.get_outcome_summary()
        assert summary["total_outcomes"] == 1
        assert summary["avg_response_days"] == 14.0
        assert summary["avg_interviews"] == 3.0
        assert summary["avg_offer_salary"] == 120000.0

    def test_conversion_funnel(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=830, status=ApplicationStatus.QUALIFIED)
        db_session.commit()

        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system")
        repo.transition(app.id, ApplicationStatus.APPROVED, "user_action")
        repo.transition(app.id, ApplicationStatus.SUBMITTED, "user_action")
        db_session.commit()

        ta = TrackingAnalytics(db_session)
        funnel = ta.get_conversion_funnel()
        assert funnel["discovered"] == 1
        assert funnel["prepared"] == 1
        assert funnel["applied"] == 1

    def test_get_bus_events(self, db_session):
        event_bus.emit("test_event", {"key": "value"}, source="test")
        event_bus.emit("test_event", {"key": "value2"}, source="test")

        ta = TrackingAnalytics(db_session)
        events = ta.get_bus_events("test_event")
        assert len(events) == 2
        assert events[0]["name"] == "test_event"

    def test_get_bus_events_filtered(self, db_session):
        event_bus.emit("event_a", {}, source="test")
        event_bus.emit("event_b", {}, source="test")

        ta = TrackingAnalytics(db_session)
        events = ta.get_bus_events("event_a")
        assert len(events) == 1
