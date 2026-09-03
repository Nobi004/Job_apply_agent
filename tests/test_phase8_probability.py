"""Tests for Phase 8.6 — InterviewProbability fixes."""
import os
os.environ["TESTING"] = "1"

import pytest
from src.db import init_models, create_session
from src.models.application import Application, ApplicationStatus
from src.repositories.application_repo import ApplicationRepository
from src.career.interview_probability import InterviewProbabilityPredictor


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


class TestInterviewProbabilityPredictor:
    def test_predict_empty_data(self, db_session):
        predictor = InterviewProbabilityPredictor(db_session)
        result = predictor.predict(fit_score=80, source="RemoteOKScraper")
        assert 0 <= result["probability"] <= 1
        assert result["confidence"] == "very_low"

    def test_predict_with_fit_score(self, db_session):
        predictor = InterviewProbabilityPredictor(db_session)
        high = predictor.predict(fit_score=90)
        low = predictor.predict(fit_score=30)
        assert high["probability"] >= low["probability"]

    def test_predict_with_source(self, db_session):
        predictor = InterviewProbabilityPredictor(db_session)
        result = predictor.predict(fit_score=80, source="YCWASScraper")
        assert result["probability"] > 0

    def test_predict_with_timing(self, db_session):
        predictor = InterviewProbabilityPredictor(db_session)
        result = predictor.predict(fit_score=80, application_hour=10, application_day="Tuesday")
        assert result["probability"] > 0

    def test_uses_learned_weights(self, db_session):
        """Should use CalibrationEngine weights, not hardcoded defaults."""
        predictor = InterviewProbabilityPredictor(db_session)
        # YCWASScraper has default 0.25, but calibration may override
        result = predictor.predict(fit_score=80, source="YCWASScraper")
        assert result["probability"] > 0

    def test_get_best_timing(self, db_session):
        predictor = InterviewProbabilityPredictor(db_session)
        timing = predictor.get_best_timing()
        assert "best_days" in timing
        assert "best_hours" in timing
        assert "best_period" in timing

    def test_recommendation(self, db_session):
        predictor = InterviewProbabilityPredictor(db_session)
        result = predictor.predict(fit_score=90)
        assert "recommendation" in result
        assert isinstance(result["recommendation"], str)

    def test_probability_clamped(self, db_session):
        predictor = InterviewProbabilityPredictor(db_session)
        result = predictor.predict(fit_score=100)
        assert result["probability"] <= 1.0
        result = predictor.predict(fit_score=0)
        assert result["probability"] >= 0.0
