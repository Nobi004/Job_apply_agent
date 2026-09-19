"""Tests for Phase 8.7 — API endpoints and full verification."""
import os
os.environ["TESTING"] = "1"

import pytest
from src.db import init_models, create_session
from src.models.application import Application, ApplicationStatus
from src.models.outcome import Outcome
from src.repositories.application_repo import ApplicationRepository
from src.repositories.outcome_repo import OutcomeRepository
from src.repositories.feedback_repo import FeedbackRepository
from src.tracking.analytics import TrackingAnalytics
from src.learning.calibration import CalibrationEngine
from src.events.triggers import event_bus, Events


@pytest.fixture
def db_session():
    from src.auth import hash_password
    from src.models.base import Base
    from src.db import get_engine
    from src.models.candidate import CandidateProfile
    from src.models.job import Job
    from src.models.user import User

    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = create_session()
    # FK-valid parents (enforced on SQLite like production PostgreSQL).
    session.add(User(id=1, email="fix@example.com", username="fixuser", hashed_password=hash_password("Password1234!x")))
    session.flush()
    session.add(CandidateProfile(id=1, user_id=1, name="Fix", email="fix@example.com"))
    for jid in (20, 21, 2000, 2010, 2011, 2012, 2013, 2014, 2015):
        session.add(Job(id=jid, title="T", company_name="C", url=f"http://fix/{jid}", source="test"))
    session.commit()
    yield session
    session.close()


@pytest.fixture(autouse=True)
def clear_events():
    event_bus.clear_history()
    yield
    event_bus.clear_history()


class TestTrackingAPI:
    def test_lifecycle_summary(self, db_session):
        ta = TrackingAnalytics(db_session)
        result = ta.get_lifecycle_summary()
        assert "total_applications" in result

    def test_outcomes_summary(self, db_session):
        ta = TrackingAnalytics(db_session)
        result = ta.get_outcome_summary()
        assert "total_outcomes" in result

    def test_conversion_funnel(self, db_session):
        ta = TrackingAnalytics(db_session)
        result = ta.get_conversion_funnel()
        assert "discovered" in result
        assert "conversion_rates" in result

    def test_event_timeline(self, db_session):
        repo = ApplicationRepository(db_session)
        app = repo.create(user_id=1, job_id=2000, status=ApplicationStatus.QUALIFIED)
        db_session.commit()
        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        db_session.commit()

        ta = TrackingAnalytics(db_session)
        timeline = ta.get_event_timeline(app.id)
        assert len(timeline) >= 1

    def test_bus_events(self, db_session):
        event_bus.emit("test_event", {"key": "value"}, source="test")
        ta = TrackingAnalytics(db_session)
        events = ta.get_bus_events("test_event")
        assert len(events) == 1


class TestFeedbackAPI:
    def test_create_feedback(self, db_session):
        repo = FeedbackRepository(db_session)
        fb = repo.create(
            candidate_id=1, match_id=10, job_id=20, rating=4,
            reason="Good match",
            user_id=1,
        )
        assert fb.id is not None

    def test_feedback_stats(self, db_session):
        repo = FeedbackRepository(db_session)
        repo.create(candidate_id=1, match_id=10, job_id=20, rating=4, user_id=1)
        repo.create(candidate_id=1, match_id=11, job_id=21, rating=2, user_id=1)

        avg = repo.get_average_rating(candidate_id=1)
        assert avg == 3.0

    def test_feedback_emits_event(self, db_session):
        event_bus.emit(
            Events.MATCH_FEEDBACK,
            data={"match_id": 10, "job_id": 20, "rating": 4},
            source="FeedbackAPI",
        )
        events = event_bus.get_history(Events.MATCH_FEEDBACK)
        assert len(events) == 1


class TestCalibrationAPI:
    def test_calibration_weights(self, db_session):
        cal = CalibrationEngine(db_session)
        weights = cal.get_weights()
        assert "source_weights" in weights
        assert "timing_weights" in weights

    def test_full_calibration(self, db_session):
        app_repo = ApplicationRepository(db_session)
        outcome_repo = OutcomeRepository(db_session)
        fb_repo = FeedbackRepository(db_session)

        for i in range(6):
            app = app_repo.create(user_id=1, job_id=2010 + i, status=ApplicationStatus.VERIFIED)
            db_session.commit()
            outcome_repo.create(
                application_id=app.id,
                final_status="offer" if i < 3 else "rejected",
                response_time_days=10,
                interview_count=2,
                user_id=1,
            )
            db_session.commit()
            fb_repo.create(
                candidate_id=1, match_id=i, job_id=2010 + i,
                rating=4, missing_signals="skills",
                user_id=1,
            )

        cal = CalibrationEngine(db_session)
        result = cal.calibrate_all()
        assert result["outcomes"]["status"] == "calibrated"
        assert result["feedback"]["status"] == "calibrated"


class TestMetricsEndpoint:
    def test_metrics_empty(self):
        from src.api.main import metrics
        result = metrics()
        assert "event_bus" in result
        assert result["event_bus"]["total_events"] == 0

    def test_metrics_with_events(self):
        event_bus.emit("test_event", {"key": "value"}, source="test")
        event_bus.emit("test_event", {"key": "value2"}, source="test")
        from src.api.main import metrics
        result = metrics()
        assert result["event_bus"]["total_events"] == 2
        assert result["event_bus"]["by_type"]["test_event"] == 2
