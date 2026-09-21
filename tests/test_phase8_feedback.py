"""Tests for Phase 8.3 — Feedback model and repository."""
import os
os.environ["TESTING"] = "1"

import pytest
from src.db import init_models, create_session
from src.models.feedback import MatchFeedback
from src.repositories.feedback_repo import FeedbackRepository


@pytest.fixture
def db_session():
    from src.auth import hash_password
    from src.models.base import Base
    from src.db import get_engine
    from src.models.candidate import CandidateProfile
    from src.models.user import User
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = create_session()
    # FK-valid parents (enforced on SQLite like production PostgreSQL).
    session.add(User(id=1, email="fix@example.com", username="fixuser", hashed_password=hash_password("Password1234!x")))
    session.flush()
    session.add(CandidateProfile(id=1, user_id=1, name="Fix", email="fix@example.com"))
    session.commit()
    yield session
    session.close()


class TestMatchFeedbackModel:
    def test_create(self, db_session):
        repo = FeedbackRepository(db_session)
        fb = repo.create(
            candidate_id=1, match_id=10, job_id=20, rating=4,
            reason="Good match on skills",
            user_id=1,
        )
        assert fb.id is not None
        assert fb.rating == 4
        assert fb.reason == "Good match on skills"

    def test_invalid_rating(self, db_session):
        repo = FeedbackRepository(db_session)
        with pytest.raises(ValueError, match="Rating must be between 1 and 5"):
            repo.create(candidate_id=1, match_id=10, job_id=20, rating=6, user_id=1)

    def test_get_by_id(self, db_session):
        repo = FeedbackRepository(db_session)
        fb = repo.create(candidate_id=1, match_id=10, job_id=20, rating=5, user_id=1)
        found = repo.get_by_id(fb.id)
        assert found.id == fb.id

    def test_get_by_match(self, db_session):
        repo = FeedbackRepository(db_session)
        repo.create(candidate_id=1, match_id=10, job_id=20, rating=4, user_id=1)
        repo.create(candidate_id=1, match_id=10, job_id=21, rating=3, user_id=1)
        fb_list = repo.get_by_match(10)
        assert len(fb_list) == 2

    def test_get_by_candidate(self, db_session):
        repo = FeedbackRepository(db_session)
        repo.create(candidate_id=1, match_id=10, job_id=20, rating=4, user_id=1)
        repo.create(candidate_id=1, match_id=11, job_id=21, rating=5, user_id=1)
        repo.create(candidate_id=2, match_id=12, job_id=22, rating=2, user_id=1)
        fb_list = repo.get_by_candidate(1)
        assert len(fb_list) == 2

    def test_average_rating(self, db_session):
        repo = FeedbackRepository(db_session)
        repo.create(candidate_id=1, match_id=10, job_id=20, rating=3, user_id=1)
        repo.create(candidate_id=1, match_id=11, job_id=21, rating=5, user_id=1)
        avg = repo.get_average_rating()
        assert avg == 4.0

    def test_average_rating_by_candidate(self, db_session):
        repo = FeedbackRepository(db_session)
        repo.create(candidate_id=1, match_id=10, job_id=20, rating=2, user_id=1)
        repo.create(candidate_id=2, match_id=11, job_id=21, rating=5, user_id=1)
        avg = repo.get_average_rating(candidate_id=1)
        assert avg == 2.0

    def test_action_distribution(self, db_session):
        repo = FeedbackRepository(db_session)
        repo.create(candidate_id=1, match_id=10, job_id=20, rating=4, preferred_action="apply", user_id=1)
        repo.create(candidate_id=1, match_id=11, job_id=21, rating=5, preferred_action="apply", user_id=1)
        repo.create(candidate_id=1, match_id=12, job_id=22, rating=2, preferred_action="skip", user_id=1)
        dist = repo.get_action_distribution()
        assert dist["apply"] == 2
        assert dist["skip"] == 1

    def test_recommendation_rate(self, db_session):
        repo = FeedbackRepository(db_session)
        repo.create(candidate_id=1, match_id=10, job_id=20, rating=4, recommendation_followed=1, user_id=1)
        repo.create(candidate_id=1, match_id=11, job_id=21, rating=3, recommendation_followed=1, user_id=1)
        repo.create(candidate_id=1, match_id=12, job_id=22, rating=2, recommendation_followed=0, user_id=1)
        rate = repo.get_recommendation_rate()
        assert rate == 66.7

    def test_missing_signals_summary(self, db_session):
        repo = FeedbackRepository(db_session)
        repo.create(candidate_id=1, match_id=10, job_id=20, rating=4, missing_signals="leadership", user_id=1)
        repo.create(candidate_id=1, match_id=11, job_id=21, rating=5, user_id=1)
        signals = repo.get_missing_signals_summary()
        assert signals == ["leadership"]
