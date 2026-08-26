"""Tests for Question Categorizer and Answer Engine."""
import pytest
from src.db import init_models, create_session
from src.candidate.evidence_store import EvidenceStore
from src.apply.questions.categorizer import QuestionCategorizer
from src.apply.questions.answer_engine import (
    QuestionAnswerEngine, AnswerResult,
)


@pytest.fixture
def categorizer():
    return QuestionCategorizer()


@pytest.fixture
def evidence_session():
    init_models()
    session = create_session()
    # Ensure test data exists
    store = EvidenceStore(session)
    profile = store.get_profile("test@example.com")
    if not profile:
        profile = store.get_or_create_profile(
            name="Test User",
            email="test@example.com",
            phone="+1234567890",
            location="San Francisco, CA",
            title="AI Engineer",
            years_experience="3",
        )
        store.add_skill(
            profile.id, "Python", "programming",
            proficiency="expert", years_experience=3, is_primary=True,
        )
        store.add_skill(
            profile.id, "LangChain", "technical",
            proficiency="advanced", years_experience=1, is_primary=False,
        )
        store.add_experience(
            profile.id, "TechCo", "AI Engineer",
            is_current=True,
        )
    yield session
    session.close()


class TestQuestionCategorizer:
    def test_categorize_personal(self, categorizer):
        assert categorizer.categorize("first_name", "First Name") == "personal"
        assert categorizer.categorize("email", "Email Address") == "personal"
        assert categorizer.categorize("phone", "Phone Number") == "personal"

    def test_categorize_experience(self, categorizer):
        assert categorizer.categorize(
            "years_experience", "Years of Experience"
        ) == "experience"
        assert categorizer.categorize(
            "current_company", "Current Company"
        ) == "experience"

    def test_categorize_skills(self, categorizer):
        assert categorizer.categorize(
            "skills", "Technical Skills"
        ) == "skills"
        assert categorizer.categorize(
            "programming_languages", "Programming Languages"
        ) == "skills"

    def test_categorize_education(self, categorizer):
        assert categorizer.categorize(
            "degree", "Highest Degree"
        ) == "education"
        assert categorizer.categorize(
            "university", "University Name"
        ) == "education"

    def test_categorize_legal(self, categorizer):
        assert categorizer.categorize(
            "work_authorization", "Work Authorization"
        ) == "legal"
        assert categorizer.categorize(
            "requires_sponsorship", "Requires Sponsorship"
        ) == "legal"

    def test_categorize_documents(self, categorizer):
        assert categorizer.categorize(
            "resume", "Upload Resume"
        ) == "documents"
        assert categorizer.categorize(
            "cover_letter", "Cover Letter"
        ) == "documents"

    def test_categorize_custom(self, categorizer):
        assert categorizer.categorize(
            "why_interested", "Why are you interested?"
        ) == "custom"
        assert categorizer.categorize(
            "additional_info", "Additional Information"
        ) == "custom"

    def test_categorize_batch(self, categorizer):
        fields = [
            {"name": "first_name", "label": "First Name"},
            {"name": "email", "label": "Email"},
            {"name": "skills", "label": "Skills"},
        ]
        result = categorizer.categorize_batch(fields)
        assert result["first_name"] == "personal"
        assert result["email"] == "personal"
        assert result["skills"] == "skills"

    def test_get_fields_needing_llm(self, categorizer):
        fields = [
            {"name": "why_interested", "label": "Why interested?",
             "category": "custom", "field_type": "textarea"},
            {"name": "first_name", "label": "First Name",
             "category": "personal", "field_type": "text"},
        ]
        result = categorizer.get_fields_needing_llm(fields)
        assert len(result) == 1
        assert result[0]["name"] == "why_interested"

    def test_get_fields_from_evidence(self, categorizer):
        fields = [
            {"name": "first_name", "label": "First Name",
             "category": "personal"},
            {"name": "why_interested", "label": "Why interested?",
             "category": "custom"},
            {"name": "skills", "label": "Skills",
             "category": "skills"},
        ]
        result = categorizer.get_fields_from_evidence(fields)
        assert len(result) == 2
        names = [f["name"] for f in result]
        assert "first_name" in names
        assert "skills" in names


class TestQuestionAnswerEngine:
    def test_answer_personal_fields(self, evidence_session):
        store = EvidenceStore(evidence_session)
        engine = QuestionAnswerEngine(store, "test@example.com")

        fields = [
            {"name": "first_name", "label": "First Name",
             "field_type": "text", "category": "personal"},
            {"name": "email", "label": "Email",
             "field_type": "email", "category": "personal"},
            {"name": "phone", "label": "Phone",
             "field_type": "tel", "category": "personal"},
        ]

        results = engine.answer_fields(fields)
        assert len(results) == 3

        # Check first name
        first_name = next(r for r in results if r.field_name == "first_name")
        assert first_name.answer == "Test"
        assert first_name.source == "evidence"
        assert first_name.confidence > 0.8

        # Check email
        email = next(r for r in results if r.field_name == "email")
        assert email.answer == "test@example.com"

    def test_answer_experience_fields(self, evidence_session):
        store = EvidenceStore(evidence_session)
        engine = QuestionAnswerEngine(store, "test@example.com")

        fields = [
            {"name": "years_experience", "label": "Years of Experience",
             "field_type": "number", "category": "experience"},
            {"name": "current_company", "label": "Current Company",
             "field_type": "text", "category": "experience"},
        ]

        results = engine.answer_fields(fields)
        assert len(results) == 2

        years = next(r for r in results if r.field_name == "years_experience")
        assert years.answer in ("3", "3.0")
        assert years.source == "evidence"

    def test_answer_legal_rules(self, evidence_session):
        store = EvidenceStore(evidence_session)
        engine = QuestionAnswerEngine(store, "test@example.com")

        fields = [
            {"name": "work_authorization", "label": "Are you authorized?",
             "field_type": "select", "category": "legal"},
            {"name": "requires_sponsorship", "label": "Need sponsorship?",
             "field_type": "select", "category": "legal"},
        ]

        results = engine.answer_fields(fields)
        auth = next(r for r in results if r.field_name == "work_authorization")
        assert auth.answer == "No"
        assert auth.source == "rule"

        sponsor = next(
            r for r in results if r.field_name == "requires_sponsorship"
        )
        assert sponsor.answer == "Yes"
        assert sponsor.source == "rule"

    def test_answer_file_upload_skipped(self, evidence_session):
        store = EvidenceStore(evidence_session)
        engine = QuestionAnswerEngine(store, "test@example.com")

        fields = [
            {"name": "resume", "label": "Upload Resume",
             "field_type": "file", "category": "documents"},
        ]

        results = engine.answer_fields(fields)
        assert results[0].source == "skip"

    def test_answer_unknown_field_needs_human(self, evidence_session):
        store = EvidenceStore(evidence_session)
        engine = QuestionAnswerEngine(store, "test@example.com")

        fields = [
            {"name": "custom_question", "label": "Tell us about yourself",
             "field_type": "textarea", "category": "custom"},
        ]

        results = engine.answer_fields(fields)
        assert results[0].needs_human is True
        assert results[0].source == "human"

    def test_get_unsupported_fields(self, evidence_session):
        store = EvidenceStore(evidence_session)
        engine = QuestionAnswerEngine(store, "test@example.com")

        fields = [
            {"name": "first_name", "label": "First Name",
             "field_type": "text", "category": "personal"},
            {"name": "custom_q", "label": "Why us?",
             "field_type": "textarea", "category": "custom"},
        ]

        unsupported = engine.get_unsupported_fields(fields)
        assert len(unsupported) == 1
        assert unsupported[0]["field"]["name"] == "custom_q"

    def test_answer_result_to_dict(self):
        result = AnswerResult(
            field_name="test",
            answer="value",
            source="evidence",
            confidence=0.9,
        )
        d = result.to_dict()
        assert d["field_name"] == "test"
        assert d["answer"] == "value"
        assert d["confidence"] == 0.9
