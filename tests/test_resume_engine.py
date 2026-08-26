"""Tests for Resume Evidence Engine."""
import pytest
from src.apply.resume_engine import (
    ResumeEvidenceEngine, EvidenceSelector, EvidenceSelection,
)


@pytest.fixture
def evidence_summary():
    return {
        "profile": {
            "name": "Test User",
            "title": "AI Engineer",
            "years_experience": "3",
            "location": "Remote",
        },
        "skills": [
            {
                "category": "LLM & GenAI",
                "items": "LangChain, LangGraph, RAG, Agentic AI, MCP",
            },
            {
                "category": "ML / Fine-Tuning",
                "items": "PyTorch, TensorFlow, LoRA, PEFT, Fine-Tuning",
            },
            {
                "category": "Cloud & DevOps",
                "items": "Docker, Kubernetes, CI/CD, GitHub Actions",
            },
            {
                "category": "Backend",
                "items": "FastAPI, Django, REST APIs, Python",
            },
        ],
        "experiences": [
            {
                "role": "AI Engineer",
                "company": "TechCo",
                "is_current": True,
                "bullets": [
                    "Built production LLM applications using LangChain.",
                    "Deployed RAG pipelines for document retrieval.",
                    "Implemented agentic workflows with tool use.",
                    "Led team of 3 engineers.",
                ],
            },
            {
                "role": "ML Intern",
                "company": "DataCo",
                "is_current": False,
                "bullets": [
                    "Built ML models using PyTorch.",
                    "Processed healthcare datasets.",
                ],
            },
        ],
        "projects": [
            {
                "name": "Voice Assistant",
                "description": "RAG-powered voice assistant with LLM.",
                "technologies": "Python, LangChain, FAISS, OpenAI",
            },
            {
                "name": "Document Parser",
                "description": "OCR pipeline for PDF extraction.",
                "technologies": "PaddleOCR, LayoutLM, Python",
            },
        ],
        "education": [
            {"institution": "MIT", "degree": "B.Sc.", "field": "CS"},
        ],
    }


@pytest.fixture
def selector():
    return EvidenceSelector()


class TestEvidenceSelector:
    def test_select_skills_reorders_by_relevance(self, selector, evidence_summary):
        job_desc = "Build LLM applications using LangChain and RAG"
        skills = selector.select_skills(evidence_summary["skills"], job_desc)

        assert len(skills) > 0
        # LLM category should be first
        assert "llm" in skills[0]["category"].lower()

    def test_select_skills_limits_categories(self, selector, evidence_summary):
        job_desc = "Build LLM applications"
        skills = selector.select_skills(
            evidence_summary["skills"], job_desc, max_categories=2
        )

        assert len(skills) <= 2

    def test_select_experiences_reorders(self, selector, evidence_summary):
        job_desc = "Build production LLM applications using LangChain"
        exps = selector.select_experiences(
            evidence_summary["experiences"], job_desc
        )

        assert len(exps) > 0
        # TechCo should be first (current role + relevant bullets)
        assert exps[0]["company"] == "TechCo"

    def test_select_experiences_limits_bullets(self, selector, evidence_summary):
        job_desc = "Build LLM applications"
        exps = selector.select_experiences(
            evidence_summary["experiences"], job_desc
        )

        # Should have max 5 bullets per experience
        for exp in exps:
            assert len(exp["bullets"]) <= 5

    def test_select_projects(self, selector, evidence_summary):
        job_desc = "Build RAG-powered voice assistants"
        projects = selector.select_projects(
            evidence_summary["projects"], job_desc
        )

        assert len(projects) > 0
        # Voice Assistant should be first
        assert "voice" in projects[0]["name"].lower()

    def test_generate_summary_includes_themes(self, selector):
        summary = selector.generate_summary(
            "Build LLM applications with RAG and agentic systems"
        )

        assert "LLM" in summary or "llm" in summary.lower()
        assert len(summary) > 50

    def test_generate_title_llm(self, selector):
        title = selector.generate_title("LLM Engineer")
        assert "LLM" in title or "Gen AI" in title

    def test_generate_title_ml(self, selector):
        title = selector.generate_title("Machine Learning Engineer")
        assert "ML" in title or "Machine Learning" in title

    def test_generate_title_default(self, selector):
        title = selector.generate_title("Product Manager")
        assert "AI Engineer" in title


class TestResumeEvidenceEngine:
    def test_build_evidence(self, evidence_summary):
        engine = ResumeEvidenceEngine()
        job = {
            "title": "AI Engineer — LLM Systems",
            "description": "Build production LLM applications using "
            "LangChain, RAG, and Docker.",
        }

        selection = engine.build_evidence(evidence_summary, job)

        assert isinstance(selection, EvidenceSelection)
        assert len(selection.skills) > 0
        assert len(selection.experiences) > 0
        assert selection.summary
        assert selection.title

    def test_build_evidence_returns_dict(self, evidence_summary):
        engine = ResumeEvidenceEngine()
        job = {"title": "ML Engineer", "description": "Machine learning"}

        selection = engine.build_evidence(evidence_summary, job)
        d = selection.to_dict()

        assert "skills" in d
        assert "experiences" in d
        assert "summary" in d
