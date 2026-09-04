"""Tests for Phase 8.4 — Calibration loop."""
import os
os.environ["TESTING"] = "1"

import pytest
import json
from src.db import init_models, create_session
from src.models.outcome import Outcome
from src.models.application import Application, ApplicationStatus
from src.models.feedback import MatchFeedback
from src.repositories.application_repo import ApplicationRepository
from src.repositories.outcome_repo import OutcomeRepository
from src.repositories.feedback_repo import FeedbackRepository
from src.learning.calibration import CalibrationEngine, WEIGHTS_FILE, DEFAULT_WEIGHTS


@pytest.fixture
def db_session():
    from src.models.base import Base
    from src.db import get_engine
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = create_session()
    yield session
    session.close()


@pytest.fixture(autouse=True)
def cleanup_weights():
    """Remove learned weights file after each test."""
    yield
    if WEIGHTS_FILE.exists():
        WEIGHTS_FILE.unlink()


class TestCalibrationEngine:
    def test_load_defaults(self, db_session):
        cal = CalibrationEngine(db_session)
        weights = cal.get_weights()
        assert weights["source_weights"]["linkedin"] == 0.9
        assert weights["min_samples_for_update"] == 5

    def test_insufficient_outcomes(self, db_session):
        cal = CalibrationEngine(db_session)
        result = cal.calibrate_from_outcomes(min_samples=5)
        assert result["status"] == "insufficient_data"

    def test_insufficient_feedback(self, db_session):
        cal = CalibrationEngine(db_session)
        result = cal.calibrate_from_feedback(min_samples=3)
        assert result["status"] == "insufficient_data"

    def test_calibrate_from_outcomes(self, db_session):
        app_repo = ApplicationRepository(db_session)
        outcome_repo = OutcomeRepository(db_session)

        for i in range(6):
            app = app_repo.create(user_id=1, job_id=900 + i, status=ApplicationStatus.VERIFIED)
            db_session.commit()
            outcome_repo.create(
                application_id=app.id,
                final_status="offer" if i < 3 else "rejected",
                response_time_days=10 + i * 5,
                interview_count=2 if i < 3 else 0,
                user_id=1,
            )
            db_session.commit()

        cal = CalibrationEngine(db_session)
        result = cal.calibrate_from_outcomes(min_samples=5)
        assert result["status"] == "calibrated"
        assert result["samples_used"] == 6

    def test_calibrate_from_feedback(self, db_session):
        fb_repo = FeedbackRepository(db_session)
        for i in range(5):
            fb_repo.create(
                candidate_id=1, match_id=i, job_id=900 + i,
                rating=2 if i < 3 else 5,
                missing_signals="leadership" if i < 3 else None,
                user_id=1,
            )

        cal = CalibrationEngine(db_session)
        result = cal.calibrate_from_feedback(min_samples=3)
        assert result["status"] == "calibrated"
        assert result["samples_used"] == 5

    def test_calibrate_all(self, db_session):
        app_repo = ApplicationRepository(db_session)
        outcome_repo = OutcomeRepository(db_session)
        fb_repo = FeedbackRepository(db_session)

        for i in range(6):
            app = app_repo.create(user_id=1, job_id=910 + i, status=ApplicationStatus.VERIFIED)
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
                candidate_id=1, match_id=i, job_id=910 + i,
                rating=4, missing_signals="skills",
                user_id=1,
            )

        cal = CalibrationEngine(db_session)
        result = cal.calibrate_all()
        assert result["outcomes"]["status"] == "calibrated"
        assert result["feedback"]["status"] == "calibrated"

    def test_reset_to_defaults(self, db_session):
        cal = CalibrationEngine(db_session)
        cal._weights["source_weights"]["test"] = 999
        cal.reset_to_defaults()
        assert cal.get_weights()["source_weights"].get("test") is None
        assert cal.get_weights()["last_calibrated"] is not None

    def test_weights_persist(self, db_session):
        app_repo = ApplicationRepository(db_session)
        outcome_repo = OutcomeRepository(db_session)
        for i in range(6):
            app = app_repo.create(user_id=1, job_id=920 + i, status=ApplicationStatus.VERIFIED)
            db_session.commit()
            outcome_repo.create(application_id=app.id, final_status="offer",
                                response_time_days=10, interview_count=2,
                                user_id=1)
            db_session.commit()

        cal1 = CalibrationEngine(db_session)
        cal1.calibrate_from_outcomes(min_samples=5)

        cal2 = CalibrationEngine(db_session)
        assert cal2.get_weights()["last_calibrated"] is not None
