"""Tests for Phase 7.2 — ApplicationService."""
import os
os.environ["TESTING"] = "1"

import pytest
from src.application.service import ApplicationService
from src.db import create_session
from src.models.application import ApplicationStatus


@pytest.fixture
def db_session():
    from src.auth import hash_password
    from src.db import get_engine
    from src.models.base import Base
    from src.models.job import Job
    from src.models.user import User
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = create_session()
    # FK-valid parents (enforced on SQLite like production PostgreSQL).
    session.add(User(id=1, email="fix@example.com", username="fixuser", hashed_password=hash_password("Password1234!x")))
    session.flush()
    for jid in (1, 2, 3, 4, 5, 6, 7, 10, 11, 20, 21, 30):
        session.add(Job(id=jid, title="T", company_name="C", url=f"http://fix/{jid}", source="test"))
    session.commit()
    yield session
    session.close()


class TestApplicationService:
    def test_create_application(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=1)
        assert app.id is not None
        assert app.status == ApplicationStatus.QUALIFIED

    def test_create_duplicate_returns_existing(self, db_session):
        svc = ApplicationService(db_session)
        app1 = svc.create_application(job_id=1)
        app2 = svc.create_application(job_id=1)
        assert app1.id == app2.id

    def test_approve(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=2)
        db_session.commit()

        # Manually transition to WAITING_FOR_REVIEW first
        from src.repositories.application_repo import ApplicationRepository
        repo = ApplicationRepository(db_session)
        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system")
        db_session.commit()

        app = svc.approve(app.id, notes="Looks good")
        assert app.status == ApplicationStatus.APPROVED

    def test_submit(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=3)
        db_session.commit()

        from src.repositories.application_repo import ApplicationRepository
        repo = ApplicationRepository(db_session)
        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system")
        repo.transition(app.id, ApplicationStatus.APPROVED, "user_action")
        db_session.commit()

        app = svc.submit(app.id)
        assert app.status == ApplicationStatus.SUBMITTED

    def test_verify(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=4)
        db_session.commit()

        from src.repositories.application_repo import ApplicationRepository
        repo = ApplicationRepository(db_session)
        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system")
        repo.transition(app.id, ApplicationStatus.APPROVED, "user_action")
        repo.transition(app.id, ApplicationStatus.SUBMITTED, "user_action")
        db_session.commit()

        app = svc.verify(app.id)
        assert app.status == ApplicationStatus.VERIFIED

    def test_reject(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=5)
        db_session.commit()

        app = svc.reject(app.id, reason="Not a good fit")
        assert app.status == ApplicationStatus.REJECTED

    def test_get_application(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=6)
        db_session.commit()

        found = svc.get_application(app.id)
        assert found is not None
        assert found.id == app.id

    def test_get_package_data(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=7)
        db_session.commit()

        data = svc.get_package_data(app.id)
        assert data is not None
        assert data["application_id"] == app.id
        assert data["status"] == "qualified"
        assert "documents" in data
        assert "events" in data

    def test_list_applications(self, db_session):
        svc = ApplicationService(db_session)
        svc.create_application(job_id=10)
        svc.create_application(job_id=11)
        db_session.commit()

        all_apps = svc.list_applications()
        assert len(all_apps) >= 2

    def test_list_by_status(self, db_session):
        svc = ApplicationService(db_session)
        svc.create_application(job_id=20)
        svc.create_application(job_id=21)
        db_session.commit()

        qualified = svc.list_applications(status=ApplicationStatus.QUALIFIED)
        assert len(qualified) >= 2

    def test_full_lifecycle(self, db_session):
        svc = ApplicationService(db_session)
        app = svc.create_application(job_id=30)
        db_session.commit()

        from src.repositories.application_repo import ApplicationRepository
        repo = ApplicationRepository(db_session)
        repo.transition(app.id, ApplicationStatus.PREPARED, "system")
        repo.transition(app.id, ApplicationStatus.WAITING_FOR_REVIEW, "system")
        db_session.commit()

        app = svc.approve(app.id)
        app = svc.submit(app.id)
        app = svc.verify(app.id)
        assert app.status == ApplicationStatus.VERIFIED

        events = repo.get_events(app.id)
        assert len(events) >= 5
