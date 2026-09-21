"""Tests for Phase 8.5 — OutcomeLearner fixes."""
import os
os.environ["TESTING"] = "1"

import pytest
from src.db import init_models, create_session
from src.models.application import Application, ApplicationStatus
from src.models.outcome import Outcome
from src.repositories.application_repo import ApplicationRepository
from src.repositories.outcome_repo import OutcomeRepository
from src.career.learning import OutcomeLearner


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
    for jid in (1000, 1001, 1002, *range(1010, 1015)):
        session.add(Job(id=jid, title="T", company_name="C", url=f"http://fix/{jid}", source="test"))
    session.commit()
    yield session
    session.close()


class TestOutcomeLearner:
    def test_record_outcome_interview(self, db_session):
        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(user_id=1, job_id=1000, status=ApplicationStatus.SUBMITTED)
        db_session.commit()

        learner = OutcomeLearner(db_session)
        learner.record_outcome(app.id, "interview")

        updated = db_session.get(Application, app.id)
        assert updated.status == ApplicationStatus.INTERVIEW
        assert updated.response_at is not None

    def test_record_outcome_offer(self, db_session):
        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(user_id=1, job_id=1001, status=ApplicationStatus.SUBMITTED)
        db_session.commit()

        learner = OutcomeLearner(db_session)
        learner.record_outcome(app.id, "offer")

        updated = db_session.get(Application, app.id)
        assert updated.status == ApplicationStatus.OFFER

    def test_record_outcome_rejected(self, db_session):
        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(user_id=1, job_id=1002, status=ApplicationStatus.SUBMITTED)
        db_session.commit()

        learner = OutcomeLearner(db_session)
        learner.record_outcome(app.id, "rejected")

        updated = db_session.get(Application, app.id)
        assert updated.status == ApplicationStatus.REJECTED

    def test_record_outcome_nonexistent(self, db_session):
        learner = OutcomeLearner(db_session)
        learner.record_outcome(9999, "interview")  # Should not raise

    def test_get_feature_weights_empty(self, db_session):
        learner = OutcomeLearner(db_session)
        weights = learner.get_feature_weights()
        assert "source" in weights
        assert "fit_score_range" in weights
        assert "timing" in weights

    def test_get_feature_weights_with_outcomes(self, db_session):
        app_repo = ApplicationRepository(db_session)
        outcome_repo = OutcomeRepository(db_session)

        for i in range(5):
            app = app_repo.create(user_id=1, job_id=1010 + i, status=ApplicationStatus.VERIFIED)
            db_session.commit()
            outcome_repo.create(
                application_id=app.id,
                final_status="offer" if i < 3 else "rejected",
                response_time_days=10 + i * 3,
                interview_count=2 if i < 3 else 0,
                user_id=1,
            )
            db_session.commit()

        learner = OutcomeLearner(db_session)
        weights = learner.get_feature_weights()

        # Timing weights should now be derived from outcomes
        assert "engagement" in weights["timing"]
        assert weights["timing"]["engagement"] > 0

    def test_timing_weights_fallback(self, db_session):
        """Without outcomes, should return default timing weights."""
        learner = OutcomeLearner(db_session)
        weights = learner.get_feature_weights()
        assert weights["timing"]["morning"] == 0.20

    def test_improvement_suggestions(self, db_session):
        learner = OutcomeLearner(db_session)
        suggestions = learner.get_improvement_suggestions()
        assert isinstance(suggestions, list)
