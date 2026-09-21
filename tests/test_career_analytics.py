"""Tests for Career Analytics and Interview Probability."""
import pytest
from datetime import datetime, timedelta
from src.db import init_models, create_session
from src.models.application import Application, ApplicationStatus
from src.models.job import Job
from src.career.analytics import CareerAnalytics
from src.career.interview_probability import InterviewProbabilityPredictor


@pytest.fixture
def career_session():
    init_models()
    session = create_session()

    # Clean up any previous test data
    session.query(Application).filter(
        Application.job_id.in_(
            session.query(Job.id).filter(Job.url.like("https://test-analytics.example.com/%"))
        )
    ).delete(synchronize_session="fetch")
    session.query(Job).filter(Job.url.like("https://test-analytics.example.com/%")).delete(synchronize_session="fetch")
    session.commit()

    # FK-valid parent (enforced on SQLite like production PostgreSQL).
    from src.auth import hash_password
    from src.models.user import User

    if not session.query(User).filter(User.id == 1).first():
        session.add(User(id=1, email="analytics@example.com", username="analyticsuser", hashed_password=hash_password("Password1234!x")))
        session.commit()

    # Create test jobs
    job1 = Job(
        title="AI Engineer", company_name="Google", source="RemoteOKScraper",
        location="Remote", url="https://test-analytics.example.com/1",
    )
    job2 = Job(
        title="ML Engineer", company_name="Meta", source="LinkedInBDScraper",
        location="Dhaka", url="https://test-analytics.example.com/2",
    )
    job3 = Job(
        title="Data Scientist", company_name="Startup", source="RemotiveScraper",
        location="Remote", url="https://test-analytics.example.com/3",
    )
    session.add_all([job1, job2, job3])
    session.flush()

    # Create applications with various outcomes
    apps = [
        Application(user_id=1, job_id=job1.id, status=ApplicationStatus.APPLIED,
                    applied_at=datetime.utcnow() - timedelta(days=30),
                    quality_score=85),
        Application(user_id=1, job_id=job1.id, status=ApplicationStatus.INTERVIEW,
                    applied_at=datetime.utcnow() - timedelta(days=25),
                    response_at=datetime.utcnow() - timedelta(days=20),
                    interview_at=datetime.utcnow() - timedelta(days=18),
                    quality_score=90),
        Application(user_id=1, job_id=job2.id, status=ApplicationStatus.REJECTED,
                    applied_at=datetime.utcnow() - timedelta(days=20),
                    response_at=datetime.utcnow() - timedelta(days=15),
                    quality_score=65),
        Application(user_id=1, job_id=job2.id, status=ApplicationStatus.OFFER,
                    applied_at=datetime.utcnow() - timedelta(days=15),
                    response_at=datetime.utcnow() - timedelta(days=10),
                    interview_at=datetime.utcnow() - timedelta(days=8),
                    offer_at=datetime.utcnow() - timedelta(days=2),
                    quality_score=92),
        Application(user_id=1, job_id=job3.id, status=ApplicationStatus.APPLIED,
                    applied_at=datetime.utcnow() - timedelta(days=5),
                    quality_score=70),
    ]
    session.add_all(apps)
    session.commit()

    yield session
    session.close()


class TestCareerAnalytics:
    def test_overview(self, career_session):
        analytics = CareerAnalytics(career_session)
        overview = analytics.get_overview(days=60)

        assert overview["total_applications"] >= 5
        assert overview["applied"] >= 5
        assert overview["interviews"] >= 1
        assert overview["offers"] >= 1
        assert overview["response_rate"] > 0
        assert overview["interview_rate"] > 0

    def test_empty_overview(self, career_session):
        analytics = CareerAnalytics(career_session)
        overview = analytics.get_overview(days=1)  # Very short window

        # May still have data, but structure should be valid
        assert "total_applications" in overview
        assert "response_rate" in overview

    def test_by_source(self, career_session):
        analytics = CareerAnalytics(career_session)
        by_source = analytics.get_by_source(days=60)

        assert isinstance(by_source, list)
        assert len(by_source) > 0
        for source in by_source:
            assert "source" in source
            assert "total" in source
            assert "interview_rate" in source

    def test_time_trends(self, career_session):
        analytics = CareerAnalytics(career_session)
        trends = analytics.get_time_trends(days=60)

        assert isinstance(trends, list)

    def test_quality_correlation(self, career_session):
        analytics = CareerAnalytics(career_session)
        corr = analytics.get_application_quality_correlation(days=60)

        assert "total_scored" in corr
        assert "avg_score_interviewed" in corr


class TestInterviewProbability:
    def test_predict_basic(self, career_session):
        predictor = InterviewProbabilityPredictor(career_session)
        result = predictor.predict(fit_score=80)

        assert "probability" in result
        assert "confidence" in result
        assert "factors" in result
        assert "recommendation" in result
        assert 0 <= result["probability"] <= 1

    def test_predict_with_timing(self, career_session):
        predictor = InterviewProbabilityPredictor(career_session)
        result = predictor.predict(
            fit_score=75,
            source="RemoteOKScraper",
            application_hour=10,
            application_day="Wednesday",
        )

        assert result["probability"] > 0
        assert len(result["factors"]) >= 3

    def test_high_fit_higher_probability(self, career_session):
        predictor = InterviewProbabilityPredictor(career_session)
        low = predictor.predict(fit_score=50)
        high = predictor.predict(fit_score=90)

        assert high["probability"] > low["probability"]

    def test_best_timing(self, career_session):
        predictor = InterviewProbabilityPredictor(career_session)
        timing = predictor.get_best_timing()

        assert "best_days" in timing
        assert "best_hours" in timing
        assert len(timing["best_days"]) > 0

    def test_confidence_levels(self, career_session):
        predictor = InterviewProbabilityPredictor(career_session)
        result = predictor.predict(fit_score=70)

        assert result["confidence"] in ("very_low", "low", "medium", "high")
