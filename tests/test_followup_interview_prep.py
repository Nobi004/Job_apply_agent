"""Tests for Follow-up Engine and Interview Prep."""
import pytest
from datetime import datetime, timedelta
from src.networking.followup import (
    FollowUpEngine,
    FollowUpSchedule,
    FollowUpPriority,
    FollowUpStatus,
)
from src.networking.interview_prep import (
    InterviewPrepEngine,
    QuestionCategory,
    CompanyResearch,
)
from src.db import init_models, create_session
from src.models.networking import Contact, FollowUpSchedule as FollowUpModel


class TestFollowUpEngine:
    def test_schedule_followup(self):
        engine = FollowUpEngine()
        schedule = engine.schedule_followup(
            contact_id=1,
            contact_name="John",
            company="Google",
            job_title="AI Engineer",
        )

        assert schedule.id is not None
        assert schedule.contact_name == "John"
        assert schedule.status == FollowUpStatus.PENDING

    def test_schedule_with_priority(self):
        engine = FollowUpEngine()
        low = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X",
            job_title="R", priority=FollowUpPriority.LOW,
        )
        urgent = engine.schedule_followup(
            contact_id=2, contact_name="B", company="Y",
            job_title="S", priority=FollowUpPriority.URGENT,
        )

        assert urgent.scheduled_date < low.scheduled_date

    def test_get_pending_followups(self):
        engine = FollowUpEngine()
        engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )
        engine.schedule_followup(
            contact_id=2, contact_name="B", company="Y", job_title="S",
        )

        pending = engine.get_pending_followups()
        assert len(pending) == 2

    def test_get_overdue_followups(self):
        engine = FollowUpEngine()
        schedule = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
            custom_interval=timedelta(days=-1),
        )

        overdue = engine.get_overdue_followups()
        assert len(overdue) == 1
        assert overdue[0].id == schedule.id

    def test_mark_sent(self):
        engine = FollowUpEngine()
        schedule = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )

        result = engine.mark_sent(schedule.id)
        assert result.status == FollowUpStatus.SENT
        assert result.sent_at is not None

    def test_mark_completed(self):
        engine = FollowUpEngine()
        schedule = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )

        engine.mark_sent(schedule.id)
        result = engine.mark_completed(schedule.id)
        assert result.status == FollowUpStatus.COMPLETED

    def test_skip_followup(self):
        engine = FollowUpEngine()
        schedule = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )

        result = engine.skip_followup(schedule.id)
        assert result.status == FollowUpStatus.SKIPPED

    def test_get_followup_history(self):
        engine = FollowUpEngine()
        engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )
        engine.schedule_followup(
            contact_id=2, contact_name="B", company="Y", job_title="S",
        )

        history = engine.get_followup_history()
        assert len(history) == 2

        filtered = engine.get_followup_history(contact_id=1)
        assert len(filtered) == 1

    def test_generate_followup_message(self):
        engine = FollowUpEngine()
        schedule = engine.schedule_followup(
            contact_id=1,
            contact_name="John",
            company="Google",
            job_title="AI Engineer",
        )

        message = engine.generate_followup_message(schedule, user_name="Nobi")
        assert "John" in message
        assert "Google" in message
        assert "Nobi" in message

    def test_stats(self):
        engine = FollowUpEngine()
        s1 = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )
        engine.schedule_followup(
            contact_id=2, contact_name="B", company="Y", job_title="S",
        )
        engine.mark_sent(s1.id)

        stats = engine.get_stats()
        assert stats["total"] == 2
        assert stats["pending"] == 1
        assert stats["sent"] == 1

    def test_reminders_created(self):
        engine = FollowUpEngine()
        schedule = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
            custom_interval=timedelta(days=7),
        )

        assert len(engine._reminders) >= 1

    def test_get_pending_reminders(self):
        engine = FollowUpEngine()
        schedule = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
            custom_interval=timedelta(hours=3),
        )

        reminders = engine.get_pending_reminders()
        assert isinstance(reminders, list)


class TestInterviewPrepEngine:
    def test_generate_prep_kit(self):
        engine = InterviewPrepEngine()
        kit = engine.generate_prep_kit("Google", "AI Engineer", is_ai_role=True)

        assert kit.company == "Google"
        assert kit.role == "AI Engineer"
        assert len(kit.questions) > 0
        assert len(kit.technical_topics) > 0
        assert len(kit.preparation_checklist) > 0

    def test_ai_role_topics(self):
        engine = InterviewPrepEngine()
        kit = engine.generate_prep_kit("OpenAI", "ML Engineer", is_ai_role=True)

        tech_questions = [
            q for q in kit.questions
            if q.category == QuestionCategory.TECHNICAL
        ]
        assert len(tech_questions) >= 3

    def test_non_ai_role_topics(self):
        engine = InterviewPrepEngine()
        kit = engine.generate_prep_kit("Amazon", "Backend Dev", is_ai_role=False)

        tech_questions = [
            q for q in kit.questions
            if q.category == QuestionCategory.TECHNICAL
        ]
        assert len(tech_questions) >= 2

    def test_questions_by_category(self):
        engine = InterviewPrepEngine()
        kit = engine.generate_prep_kit("Meta", "Engineer")

        behavioral = engine.get_questions_by_category(
            kit, QuestionCategory.BEHAVIORAL
        )
        assert len(behavioral) >= 3

    def test_question_count(self):
        engine = InterviewPrepEngine()
        kit = engine.generate_prep_kit("Google", "AI Engineer")

        counts = engine.get_question_count(kit)
        assert "behavioral" in counts
        assert "technical" in counts

    def test_company_research_template(self):
        engine = InterviewPrepEngine()
        research = engine.generate_company_research_template("Google")

        assert research.company_name == "Google"
        assert len(research.interview_tips) > 0

    def test_prep_kit_with_research(self):
        engine = InterviewPrepEngine()
        research = CompanyResearch(
            company_name="Google",
            industry="Tech",
            products=["Search", "Cloud"],
            tech_stack=["Python", "Go"],
        )
        kit = engine.generate_prep_kit(
            "Google", "AI Engineer", company_research=research
        )

        assert kit.company_research is not None
        assert kit.company_research.industry == "Tech"

    def test_retrieve_prep_kit(self):
        engine = InterviewPrepEngine()
        engine.generate_prep_kit("Google", "AI Engineer")

        retrieved = engine.get_prep_kit("Google", "AI Engineer")
        assert retrieved is not None
        assert retrieved.company == "Google"

    def test_retrieve_nonexistent(self):
        engine = InterviewPrepEngine()
        retrieved = engine.get_prep_kit("Nonexistent", "Role")
        assert retrieved is None

    def test_day_of_tips(self):
        engine = InterviewPrepEngine()
        kit = engine.generate_prep_kit("Google", "AI Engineer")

        assert len(kit.day_of_tips) > 0
        assert any("thank-you" in tip.lower() for tip in kit.day_of_tips)

    def test_questions_for_interviewer(self):
        engine = InterviewPrepEngine()
        kit = engine.generate_prep_kit("Google", "AI Engineer")

        questions_for_them = [
            q for q in kit.questions
            if q.category == QuestionCategory.QUESTIONS_FOR_THEM
        ]
        assert len(questions_for_them) >= 5


@pytest.fixture
def db_session():
    """Create a fresh database session for follow-up DB tests."""
    from src.auth import hash_password
    from src.models.base import Base
    from src.db import get_engine
    from src.models.networking import Contact
    from src.models.user import User
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    session = create_session()
    # FK-valid parents (enforced on SQLite like production PostgreSQL).
    session.add(User(id=1, email="fix@example.com", username="fixuser", hashed_password=hash_password("Password1234!x")))
    session.flush()
    session.add(Contact(id=1, user_id=1, name="John", company_name="Google"))
    session.add(Contact(id=2, user_id=1, name="Jane", company_name="Meta"))
    session.commit()
    yield session
    session.close()


class TestFollowUpEngineDB:
    """Tests for database-backed follow-up engine."""

    def test_schedule_followup_db(self, db_session):
        engine = FollowUpEngine(session=db_session, user_id=1)
        schedule = engine.schedule_followup(
            contact_id=1,
            contact_name="John",
            company="Google",
            job_title="AI Engineer",
        )
        db_session.commit()

        assert schedule.id is not None
        assert schedule.contact_name == "John"
        assert schedule.status == "pending"

    def test_get_pending_followups_db(self, db_session):
        engine = FollowUpEngine(session=db_session, user_id=1)
        engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )
        engine.schedule_followup(
            contact_id=2, contact_name="B", company="Y", job_title="S",
        )
        db_session.commit()

        pending = engine.get_pending_followups()
        assert len(pending) == 2

    def test_mark_sent_db(self, db_session):
        engine = FollowUpEngine(session=db_session, user_id=1)
        schedule = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )
        db_session.commit()

        result = engine.mark_sent(schedule.id)
        assert result.status == "sent"
        assert result.sent_at is not None

    def test_mark_completed_db(self, db_session):
        engine = FollowUpEngine(session=db_session, user_id=1)
        schedule = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )
        db_session.commit()

        engine.mark_sent(schedule.id)
        result = engine.mark_completed(schedule.id)
        assert result.status == "completed"

    def test_get_stats_db(self, db_session):
        engine = FollowUpEngine(session=db_session, user_id=1)
        s1 = engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )
        engine.schedule_followup(
            contact_id=2, contact_name="B", company="Y", job_title="S",
        )
        db_session.commit()

        engine.mark_sent(s1.id)
        db_session.commit()

        stats = engine.get_stats()
        assert stats["total"] == 2
        assert stats["pending"] == 1
        assert stats["sent"] == 1

    def test_get_followup_history_db(self, db_session):
        engine = FollowUpEngine(session=db_session, user_id=1)
        engine.schedule_followup(
            contact_id=1, contact_name="A", company="X", job_title="R",
        )
        engine.schedule_followup(
            contact_id=2, contact_name="B", company="Y", job_title="S",
        )
        db_session.commit()

        history = engine.get_followup_history()
        assert len(history) == 2

        filtered = engine.get_followup_history(contact_id=1)
        assert len(filtered) == 1

    def test_generate_message_db(self, db_session):
        engine = FollowUpEngine(session=db_session, user_id=1)
        schedule = engine.schedule_followup(
            contact_id=1,
            contact_name="John",
            company="Google",
            job_title="AI Engineer",
        )
        db_session.commit()

        message = engine.generate_followup_message(schedule, user_name="Nobi")
        assert "John" in message
        assert "Google" in message
