"""Tests for Phase 7.6 — Outcome model + repository."""
import os
os.environ["TESTING"] = "1"

import pytest
from src.db import init_models, create_session
from src.models.application import Application, ApplicationStatus
from src.models.outcome import Outcome
from src.repositories.application_repo import ApplicationRepository
from src.repositories.outcome_repo import OutcomeRepository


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
    for jid in (500, 501, 502, 700, *range(600, 605)):
        session.add(Job(id=jid, title="T", company_name="C", url=f"http://fix/{jid}", source="test"))
    session.commit()
    yield session
    session.close()


class TestOutcomeModel:
    def test_create_outcome(self, db_session):
        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(user_id=1, job_id=500, status=ApplicationStatus.VERIFIED)
        db_session.commit()

        outcome_repo = OutcomeRepository(db_session)
        outcome = outcome_repo.create(
            application_id=app.id,
            final_status="offer",
            response_time_days=14,
            interview_count=3,
            offer_salary=120000.0,
            user_id=1,
        )
        db_session.commit()

        assert outcome.id is not None
        assert outcome.final_status == "offer"
        assert outcome.offer_salary == 120000.0

    def test_to_dict(self, db_session):
        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(user_id=1, job_id=501, status=ApplicationStatus.REJECTED)
        db_session.commit()

        outcome_repo = OutcomeRepository(db_session)
        outcome = outcome_repo.create(
            application_id=app.id,
            final_status="rejected",
            rejection_reason="Position filled",
            user_id=1,
        )
        db_session.commit()

        d = outcome.to_dict()
        assert d["final_status"] == "rejected"
        assert d["rejection_reason"] == "Position filled"

    def test_get_by_application_id(self, db_session):
        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(user_id=1, job_id=502, status=ApplicationStatus.VERIFIED)
        db_session.commit()

        outcome_repo = OutcomeRepository(db_session)
        outcome_repo.create(application_id=app.id, final_status="no_response", user_id=1)
        db_session.commit()

        found = outcome_repo.get_by_application_id(app.id)
        assert found is not None
        assert found.final_status == "no_response"

    def test_get_analytics(self, db_session):
        app_repo = ApplicationRepository(db_session)
        apps = []
        for i in range(5):
            app = app_repo.create(user_id=1, job_id=600 + i, status=ApplicationStatus.VERIFIED)
            apps.append(app)
        db_session.commit()

        outcome_repo = OutcomeRepository(db_session)
        outcome_repo.create(application_id=apps[0].id, final_status="offer", interview_count=3, user_id=1)
        outcome_repo.create(application_id=apps[1].id, final_status="rejected", interview_count=1, user_id=1)
        outcome_repo.create(application_id=apps[2].id, final_status="no_response", user_id=1)
        outcome_repo.create(application_id=apps[3].id, final_status="offer", interview_count=2, user_id=1)
        outcome_repo.create(application_id=apps[4].id, final_status="rejected", interview_count=0, user_id=1)
        db_session.commit()

        analytics = outcome_repo.get_analytics()
        assert analytics["total_outcomes"] == 5
        assert analytics["response_rate"] == 80.0
        assert analytics["interview_rate"] == 60.0
        assert analytics["offer_rate"] == 40.0

    def test_get_analytics_empty(self, db_session):
        outcome_repo = OutcomeRepository(db_session)
        analytics = outcome_repo.get_analytics()
        assert analytics["total_outcomes"] == 0
        assert analytics["response_rate"] == 0

    def test_duplicate_outcome_prevented(self, db_session):
        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(user_id=1, job_id=700, status=ApplicationStatus.VERIFIED)
        db_session.commit()

        outcome_repo = OutcomeRepository(db_session)
        outcome_repo.create(application_id=app.id, final_status="offer", user_id=1)
        db_session.commit()

        existing = outcome_repo.get_by_application_id(app.id)
        assert existing is not None
