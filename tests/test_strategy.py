"""Tests for Career Strategy Agent and Report."""
import pytest
from src.db import init_models, create_session
from src.models.application import Application, ApplicationStatus
from src.models.job import Job
from src.career.strategy import CareerStrategyAgent
from src.career.report import CareerReport


@pytest.fixture
def strategy_session():
    init_models()
    session = create_session()

    # Clean up
    session.query(Application).filter(
        Application.job_id.in_(
            session.query(Job.id).filter(Job.url.like("https://test-strategy.example.com/%"))
        )
    ).delete(synchronize_session="fetch")
    session.query(Job).filter(Job.url.like("https://test-strategy.example.com/%")).delete(synchronize_session="fetch")
    session.commit()

    # FK-valid parent (enforced on SQLite like production PostgreSQL).
    from src.auth import hash_password
    from src.models.user import User

    if not session.query(User).filter(User.id == 1).first():
        session.add(User(id=1, email="strategy@example.com", username="strategyuser", hashed_password=hash_password("Password1234!x")))
        session.commit()

    # Create test data
    job1 = Job(
        title="AI Engineer", company_name="AIStartup", source="RemoteOKScraper",
        location="Remote", url="https://test-strategy.example.com/1",
    )
    job2 = Job(
        title="ML Engineer", company_name="BigTech", source="LinkedInBDScraper",
        location="Dhaka", url="https://test-strategy.example.com/2",
    )
    session.add_all([job1, job2])
    session.flush()

    from datetime import datetime, timedelta
    apps = [
        Application(user_id=1, job_id=job1.id, status=ApplicationStatus.INTERVIEW,
                    applied_at=datetime.utcnow() - timedelta(days=10),
                    response_at=datetime.utcnow() - timedelta(days=8),
                    quality_score=85),
        Application(user_id=1, job_id=job2.id, status=ApplicationStatus.REJECTED,
                    applied_at=datetime.utcnow() - timedelta(days=5),
                    quality_score=60),
    ]
    session.add_all(apps)
    session.commit()

    yield session
    session.close()


class TestCareerStrategy:
    def test_get_strategy(self, strategy_session):
        agent = CareerStrategyAgent(strategy_session)
        strategy = agent.get_strategy(days=30)

        assert "overview" in strategy
        assert "insights" in strategy
        assert "action_items" in strategy
        assert "source_breakdown" in strategy
        assert "timing_recommendation" in strategy

    def test_quick_summary(self, strategy_session):
        agent = CareerStrategyAgent(strategy_session)
        summary = agent.get_quick_summary()

        assert isinstance(summary, str)
        assert len(summary) > 20


class TestCareerReport:
    def test_weekly_report(self, strategy_session):
        agent = CareerStrategyAgent(strategy_session)
        report = CareerReport(agent)
        text = report.weekly_report()

        assert "Weekly Career Report" in text
        assert "Applications" in text

    def test_monthly_report(self, strategy_session):
        agent = CareerStrategyAgent(strategy_session)
        report = CareerReport(agent)
        text = report.monthly_report()

        assert "Monthly Career Report" in text

    def test_quick_summary(self, strategy_session):
        agent = CareerStrategyAgent(strategy_session)
        report = CareerReport(agent)
        summary = report.quick_summary()

        assert isinstance(summary, str)
