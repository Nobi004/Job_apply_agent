"""Tests for Job and Application repositories."""
import pytest
from src.db import init_models, create_session
from src.repositories.job_repo import JobRepository
from src.repositories.application_repo import ApplicationRepository
from src.models.application import ApplicationStatus


@pytest.fixture
def db_session():
    """Create a fresh database session for each test."""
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
    session.add(Job(id=1, title="T", company_name="C", url="http://fix/1", source="test"))
    session.commit()
    yield session
    session.close()


class TestJobRepository:
    def test_save_job(self, db_session):
        repo = JobRepository(db_session)
        job_data = {
            "title": "AI Engineer",
            "company": "Google",
            "location": "Remote",
            "url": "https://example.com/job/1",
            "source": "Remotive",
            "description": "Build AI systems",
            "remote": True,
            "tags": ["python", "ai"],
            "match_score": 85.0,
        }
        job_id = repo.save(job_data)
        assert job_id is not None

    def test_save_duplicate_url(self, db_session):
        repo = JobRepository(db_session)
        job_data = {
            "title": "AI Engineer",
            "company": "Google",
            "url": "https://example.com/job/1",
            "match_score": 85.0,
        }
        id1 = repo.save(job_data)
        id2 = repo.save(job_data)
        assert id1 == id2

    def test_get_by_id(self, db_session):
        repo = JobRepository(db_session)
        job_data = {
            "title": "ML Engineer",
            "company": "Meta",
            "url": "https://example.com/job/2",
            "match_score": 90.0,
        }
        job_id = repo.save(job_data)
        db_session.commit()

        job = repo.get_by_id(job_id)
        assert job is not None
        assert job.title == "ML Engineer"
        assert job.company_name == "Meta"

    def test_get_by_url(self, db_session):
        repo = JobRepository(db_session)
        job_data = {
            "title": "Data Scientist",
            "company": "Amazon",
            "url": "https://example.com/job/3",
            "match_score": 75.0,
        }
        repo.save(job_data)
        db_session.commit()

        job = repo.get_by_url("https://example.com/job/3")
        assert job is not None
        assert job.title == "Data Scientist"

    def test_get_all(self, db_session):
        repo = JobRepository(db_session)
        repo.save({"title": "Job 1", "company": "A", "url": "https://a.com", "match_score": 80})
        repo.save({"title": "Job 2", "company": "B", "url": "https://b.com", "match_score": 70})
        db_session.commit()

        jobs = repo.get_all()
        # Fixture seeds one FK-parent job (id=1) alongside the two created here.
        assert len(jobs) == 3

    def test_get_pending(self, db_session):
        repo = JobRepository(db_session)
        repo.save({"title": "Job 1", "company": "A", "url": "https://a.com", "match_score": 80})
        repo.save({"title": "Job 2", "company": "B", "url": "https://b.com", "match_score": 40})
        db_session.commit()

        pending = repo.get_pending(min_score=50)
        assert len(pending) == 1
        assert pending[0].title == "Job 1"

    def test_has_user_applied(self, db_session):
        from src.models.application import Application, ApplicationStatus
        repo = JobRepository(db_session)
        job_id = repo.save({
            "title": "Test",
            "company": "X",
            "url": "https://x.com",
            "match_score": 80,
        })
        db_session.commit()

        assert not repo.has_user_applied(job_id, user_id=1)

        app = Application(user_id=1, job_id=job_id, status=ApplicationStatus.SUBMITTED)
        db_session.add(app)
        db_session.commit()

        assert repo.has_user_applied(job_id, user_id=1)
        assert not repo.has_user_applied(job_id, user_id=999)

    def test_get_user_applied_job_ids(self, db_session):
        from src.models.application import Application, ApplicationStatus
        repo = JobRepository(db_session)
        repo.save({"title": "Job 1", "company": "A", "url": "https://a.com", "match_score": 80})
        repo.save({"title": "Job 2", "company": "B", "url": "https://b.com", "match_score": 70})
        db_session.commit()

        app = Application(user_id=1, job_id=1, status=ApplicationStatus.SUBMITTED)
        db_session.add(app)
        db_session.commit()

        applied_ids = repo.get_user_applied_job_ids(user_id=1)
        assert 1 in applied_ids
        assert 2 not in applied_ids

    def test_get_stats(self, db_session):
        repo = JobRepository(db_session)
        repo.save({"title": "Job 1", "company": "A", "url": "https://a.com", "match_score": 80})
        repo.save({"title": "Job 2", "company": "B", "url": "https://b.com", "match_score": 40})
        db_session.commit()

        stats = repo.get_stats()
        # Fixture seeds one FK-parent job (score 0): total 3, matched 1.
        assert stats["total_jobs"] == 3
        assert stats["matched"] == 1
        assert stats["applied"] == 0
        assert stats["pending"] == 3

    def test_to_dict(self, db_session):
        repo = JobRepository(db_session)
        job_id = repo.save({
            "title": "AI Engineer",
            "company": "Google",
            "url": "https://google.com/jobs/1",
            "match_score": 85.0,
            "tags": ["python", "ai"],
        })
        db_session.commit()

        job = repo.get_by_id(job_id)
        d = repo.to_dict(job)
        assert d["title"] == "AI Engineer"
        assert d["company_name"] == "Google"
        assert d["total_score"] == 85.0
        assert "python" in d["tags"]


class TestApplicationRepository:
    def test_create_application(self, db_session):
        # First create a job
        job_repo = JobRepository(db_session)
        job_id = job_repo.save({
            "title": "Test Job",
            "company": "TestCo",
            "url": "https://test.com/1",
        })
        db_session.commit()

        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(job_id=job_id, user_id=1)
        assert app.id is not None
        assert app.status == ApplicationStatus.DISCOVERED

    def test_transition_valid(self, db_session):
        job_repo = JobRepository(db_session)
        job_id = job_repo.save({
            "title": "Test Job",
            "company": "TestCo",
            "url": "https://test.com/2",
        })
        db_session.commit()

        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(job_id=job_id, user_id=1)
        db_session.commit()

        updated = app_repo.transition(
            app.id,
            ApplicationStatus.QUALIFIED,
            trigger="agent_action",
            details="Score above threshold",
        )
        assert updated.status == ApplicationStatus.QUALIFIED

    def test_transition_invalid(self, db_session):
        job_repo = JobRepository(db_session)
        job_id = job_repo.save({
            "title": "Test Job",
            "company": "TestCo",
            "url": "https://test.com/3",
        })
        db_session.commit()

        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(job_id=job_id, user_id=1)
        db_session.commit()

        with pytest.raises(ValueError, match="Invalid transition"):
            app_repo.transition(
                app.id,
                ApplicationStatus.OFFER,  # Can't go from DISCOVERED to OFFER
            )

    def test_get_by_job_id(self, db_session):
        job_repo = JobRepository(db_session)
        job_id = job_repo.save({
            "title": "Test Job",
            "company": "TestCo",
            "url": "https://test.com/4",
        })
        db_session.commit()

        app_repo = ApplicationRepository(db_session)
        app_repo.create(job_id=job_id, user_id=1)
        db_session.commit()

        app = app_repo.get_by_job_id(job_id)
        assert app is not None

    def test_add_document(self, db_session):
        job_repo = JobRepository(db_session)
        job_id = job_repo.save({
            "title": "Test Job",
            "company": "TestCo",
            "url": "https://test.com/5",
        })
        db_session.commit()

        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(job_id=job_id, user_id=1)
        db_session.commit()

        doc = app_repo.add_document(
            app.id,
            doc_type="resume",
            file_path="/path/to/resume.pdf",
            quality_score=90,
            truth_level="VERIFIED",
        )
        assert doc.id is not None

    def test_get_events(self, db_session):
        job_repo = JobRepository(db_session)
        job_id = job_repo.save({
            "title": "Test Job",
            "company": "TestCo",
            "url": "https://test.com/6",
        })
        db_session.commit()

        app_repo = ApplicationRepository(db_session)
        app = app_repo.create(job_id=job_id, user_id=1)
        app_repo.transition(app.id, ApplicationStatus.QUALIFIED)
        db_session.commit()

        events = app_repo.get_events(app.id)
        assert len(events) == 2  # creation + transition

    def test_get_stats(self, db_session):
        job_repo = JobRepository(db_session)
        for i in range(3):
            job_repo.save({
                "title": f"Job {i}",
                "company": "Co",
                "url": f"https://test.com/stats/{i}",
            })
        db_session.commit()

        app_repo = ApplicationRepository(db_session)
        job1 = job_repo.get_by_url("https://test.com/stats/0")
        job2 = job_repo.get_by_url("https://test.com/stats/1")
        app_repo.create(job_id=job1.id, user_id=1)
        app2 = app_repo.create(job_id=job2.id, user_id=1)
        app_repo.transition(app2.id, ApplicationStatus.QUALIFIED)
        db_session.commit()

        stats = app_repo.get_stats()
        assert stats["discovered"] == 1
        assert stats["qualified"] == 1
        assert stats["total"] == 2
