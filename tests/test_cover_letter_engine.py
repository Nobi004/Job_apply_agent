"""Tests for Cover Letter Evidence Engine."""
import pytest
from src.db import init_models, create_session
from src.candidate.evidence_store import EvidenceStore
from src.apply.cover_letter_engine import CoverLetterEvidenceEngine


@pytest.fixture
def evidence_session():
    init_models()
    session = create_session()
    store = EvidenceStore(session)

    profile = store.get_profile("cl_test@example.com")
    if not profile:
        profile = store.get_or_create_profile(
            name="Test Candidate",
            email="cl_test@example.com",
            phone="+1234567890",
            location="Remote",
            title="AI Engineer",
            years_experience="3",
        )
        store.add_skill(
            profile.id, "Python", "programming",
            proficiency="expert", years_experience=3, is_primary=True,
        )
        store.add_skill(
            profile.id, "LangChain", "technical",
            proficiency="advanced", years_experience=1, is_primary=True,
        )
        exp = store.add_experience(
            profile.id, "TechCo", "AI Engineer",
            is_current=True,
        )
        store.add_achievement(
            exp.id, "Built production LLM applications",
            metric="$200K revenue impact",
        )
        store.add_project(
            profile.id, "RAG Assistant",
            "RAG-powered voice assistant",
            technologies="Python, LangChain, FAISS",
        )
    yield session
    session.close()


@pytest.fixture
def sample_job():
    return {
        "title": "AI Engineer — LLM Systems",
        "company": "StartupAI",
        "description": "Build production LLM applications using "
        "LangChain, RAG, and Docker. 3+ years experience required.",
    }


class TestCoverLetterEvidenceEngine:
    def test_generates_cover_letter(self, evidence_session, sample_job):
        store = EvidenceStore(evidence_session)
        engine = CoverLetterEvidenceEngine(store, "cl_test@example.com")

        letter = engine.generate(sample_job)

        assert isinstance(letter, str)
        assert len(letter) > 100
        assert "StartupAI" in letter
        assert "AI Engineer" in letter

    def test_includes_evidence(self, evidence_session, sample_job):
        store = EvidenceStore(evidence_session)
        engine = CoverLetterEvidenceEngine(store, "cl_test@example.com")

        letter = engine.generate(sample_job)

        # Should mention the company
        assert "StartupAI" in letter
        # Should have greeting
        assert "Dear" in letter
        # Should have closing
        assert "Best regards" in letter

    def test_personalizes_for_job(self, evidence_session):
        store = EvidenceStore(evidence_session)
        engine = CoverLetterEvidenceEngine(store, "cl_test@example.com")

        job_ml = {
            "title": "ML Engineer",
            "company": "MLCorp",
            "description": "Machine learning models using PyTorch",
        }
        job_llm = {
            "title": "LLM Engineer",
            "company": "LLMInc",
            "description": "Build LLM applications with LangChain",
        }

        letter_ml = engine.generate(job_ml)
        letter_llm = engine.generate(job_llm)

        # Letters should be different
        assert letter_ml != letter_llm
        # Each should mention its company
        assert "MLCorp" in letter_ml
        assert "LLMInc" in letter_llm

    def test_fallback_when_no_profile(self, evidence_session):
        store = EvidenceStore(evidence_session)
        engine = CoverLetterEvidenceEngine(store, "nonexistent@example.com")

        job = {
            "title": "Software Engineer",
            "company": "TestCo",
            "description": "Build software",
        }

        letter = engine.generate(job)

        assert "TestCo" in letter
        assert "Dear Hiring Manager" in letter
        assert len(letter) > 50

    def test_with_style_samples(self, evidence_session, sample_job):
        store = EvidenceStore(evidence_session)
        engine = CoverLetterEvidenceEngine(store, "cl_test@example.com")

        style_samples = [
            "Furthermore, I would like to express my strong interest. "
            "Therefore, I believe my qualifications are suitable.",
        ]

        letter = engine.generate(sample_job, style_samples=style_samples)

        assert len(letter) > 100
