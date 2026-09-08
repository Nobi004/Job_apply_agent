"""Integration test for the wired-up Phase 2A pipeline."""
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from src.db import init_models, create_session
from src.candidate.evidence_store import EvidenceStore
from src.matching.fit_scorer import JobFitScorer, FitBreakdown
from src.matching.explainer import JobExplainer
from src.matching.priority import ApplicationPriorityCalculator
from src.apply.quality import ApplicationQualityScorer
from src.apply.approval_queue import ApprovalQueue


@pytest.fixture
def sample_jobs():
    return [
        {
            "title": "AI Engineer — LLM Systems",
            "company": "TechStartup Inc",
            "description": "Build production LLM applications using Python, "
            "LangChain, RAG, and Docker. 3+ years experience required.",
            "location": "Remote",
            "remote": True,
            "url": "https://example.com/job/1",
            "source": "test",
            "salary": "$90k-$120k",
        },
        {
            "title": "Data Analyst",
            "company": "BigCorp",
            "description": "Analyze data using SQL and Excel. "
            "Onsite in New York.",
            "location": "New York, NY",
            "remote": False,
            "url": "https://example.com/job/2",
            "source": "test",
            "salary": "$60k-$80k",
        },
    ]


@pytest.fixture
def candidate_profile():
    return {
        "title": "AI Engineer",
        "years_experience": "1.5+",
        "requires_sponsorship": True,
        "authorized_to_work": False,
        "willing_to_relocate": True,
        "location": "Dhaka, Bangladesh",
        "remote_only": True,
    }


@pytest.fixture
def candidate_skills():
    return [
        "python", "langchain", "langgraph", "rag",
        "fastapi", "docker", "kubernetes", "pytorch",
    ]


class TestPipelineIntegration:
    def test_full_scoring_pipeline(
        self, sample_jobs, candidate_profile, candidate_skills
    ):
        """Test: search results → fit scoring → explanation → priority."""
        # 1. Score jobs
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        for job in sample_jobs:
            fit = scorer.score(job)
            job["fit_breakdown"] = fit.to_dict()
            job["match_score"] = fit.total

        # AI Engineer should score higher than Data Analyst
        assert sample_jobs[0]["match_score"] > sample_jobs[1]["match_score"]

        # 2. Generate explanations
        explainer = JobExplainer()
        for job in sample_jobs:
            fit_data = job["fit_breakdown"]
            fit = FitBreakdown(**{
                k: v for k, v in fit_data.items()
                if k not in ("strengths", "risks")
            })
            fit.strengths = fit_data.get("strengths", [])
            fit.risks = fit_data.get("risks", [])

            job["explanation"] = explainer.explain(job, fit)
            job["explanation_short"] = explainer.explain_short(job, fit)

            assert job["explanation"]
            assert len(job["explanation"]) > 20

        # 3. Prioritize
        priority_calc = ApplicationPriorityCalculator()
        prefs = {
            "requires_sponsorship": True,
            "remote_only": True,
        }
        for job in sample_jobs:
            fit_data = job["fit_breakdown"]
            fit = FitBreakdown(**{
                k: v for k, v in fit_data.items()
                if k not in ("strengths", "risks")
            })
            fit.strengths = fit_data.get("strengths", [])
            fit.risks = fit_data.get("risks", [])

            priority = priority_calc.calculate(fit, job, preferences=prefs)
            job["priority"] = priority.to_dict()

            assert "tier" in job["priority"]
            assert "final_priority" in job["priority"]

        # 4. Sort by priority
        sample_jobs.sort(
            key=lambda j: j["priority"]["final_priority"], reverse=True
        )

        # AI Engineer should be ranked higher
        assert sample_jobs[0]["company"] == "TechStartup Inc"

    def test_quality_scoring(
        self, sample_jobs, candidate_profile, candidate_skills
    ):
        """Test: generated documents → quality check."""
        scorer = ApplicationQualityScorer()

        resume_text = (
            "John Doe\nPython, LangChain, RAG, Docker\n"
            "EXPERIENCE\nAI Engineer at TechCo\n"
            "Built LLM applications using Python and LangChain.\n"
        )
        cover_text = (
            "Dear Hiring Manager,\n\n"
            "I am interested in the AI Engineer position at TechStartup. "
            "With experience in Python, LangChain, and RAG, I can contribute "
            "immediately. I look forward to discussing this opportunity.\n\n"
            "Best regards,\nJohn"
        )

        report = scorer.score(
            job=sample_jobs[0],
            resume_text=resume_text,
            cover_letter_text=cover_text,
            candidate_skills=candidate_skills,
        )

        assert 0 <= report.overall_score <= 100
        assert report.recommendation in ["apply", "review", "do_not_apply"]
        assert isinstance(report.issues, list)
        assert isinstance(report.strengths, list)

    def test_approval_queue_flow(self):
        """Test: documents → queue → approve/reject."""
        queue = ApprovalQueue()
        queue._save_index([])  # Clean slate

        # Add documents
        id1 = queue.add_document(
            doc_type="resume",
            job_title="AI Engineer",
            company="TestCo",
            content="Resume content here",
            quality_score=85,
        )
        id2 = queue.add_document(
            doc_type="cover_letter",
            job_title="AI Engineer",
            company="TestCo",
            content="Cover letter content here",
            quality_score=78,
        )

        # Check pending
        pending = queue.get_pending()
        assert len(pending) == 2

        # Approve one, reject other
        queue.approve(id1, notes="Good quality")
        queue.reject(id2, notes="Needs revision")

        stats = queue.get_stats()
        assert stats["approved"] >= 1
        assert stats["rejected"] >= 1
        assert stats["pending"] == 0

        # Clean up
        queue._save_index([])

    def test_evidence_store_migration(self, tmp_path):
        """Test: user_data.json → EvidenceStore migration."""
        import json

        # Create a minimal user_data.json for testing
        user_data = {
            "personal_info": {
                "full_name": "Test Migrator",
                "email": "migrator@test.com",
                "phone": "+1234567890",
                "location": "Test City",
            },
            "professional": {
                "current_title": "Software Engineer",
                "summary": "Test summary",
                "skills": ["python", "fastapi", "docker"],
                "target_role": "Backend Engineer",
            },
            "work_authorization": {
                "requires_sponsorship": False,
                "willing_to_relocate": True,
            },
        }
        user_data_path = tmp_path / "user_data.json"
        user_data_path.write_text(json.dumps(user_data), encoding="utf-8")

        init_models()
        session = create_session()
        try:
            store = EvidenceStore(session)
            store.migrate_from_user_data(str(user_data_path))

            profile = store.get_profile("migrator@test.com")
            assert profile is not None
            assert profile.name == "Test Migrator"

            skills = store.get_skill_names(profile.id)
            assert len(skills) > 0
            assert "python" in [s.lower() for s in skills]
        finally:
            session.close()
