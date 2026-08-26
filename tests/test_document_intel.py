"""Tests for Document Intelligence features."""
import pytest
from src.apply.quality import ApplicationQualityScorer, QualityReport
from src.apply.style_analyzer import WritingStyleAnalyzer, StyleProfile
from src.apply.approval_queue import ApprovalQueue, ApprovalStatus


@pytest.fixture
def sample_job():
    return {
        "title": "AI Engineer — LLM Systems",
        "company": "TechStartup Inc",
        "description": "We are looking for an AI Engineer with Python, "
        "LangChain, and RAG experience. Build production LLM applications.",
        "remote": True,
        "salary_min": 90000,
        "salary_max": 120000,
        "min_experience_years": 2,
    }


@pytest.fixture
def sample_resume():
    return (
        "John Doe\n"
        "Email: john@example.com\n\n"
        "SKILLS\n"
        "Python, LangChain, RAG, FastAPI, Docker\n\n"
        "EXPERIENCE\n"
        "AI Engineer at TechCo (2023-present)\n"
        "Built production LLM applications using Python and LangChain.\n"
        "Designed RAG pipelines for document retrieval.\n\n"
        "EDUCATION\n"
        "B.Sc. Computer Science, MIT 2022\n"
    )


@pytest.fixture
def sample_cover_letter():
    return (
        "Dear Hiring Manager,\n\n"
        "I am writing to express my interest in the AI Engineer "
        "position at TechStartup Inc. With hands-on experience "
        "building production LLM applications using Python, "
        "LangChain, and RAG architectures, I am excited about "
        "this opportunity.\n\n"
        "In my current role, I have designed and deployed "
        "multi-agent systems that improved efficiency by 40%.\n\n"
        "I look forward to discussing how my skills align "
        "with your needs.\n\n"
        "Best regards,\n"
        "John Doe"
    )


class TestApplicationQualityScorer:
    def test_score_returns_quality_report(
        self, sample_job, sample_resume, sample_cover_letter
    ):
        scorer = ApplicationQualityScorer()
        report = scorer.score(
            job=sample_job,
            resume_text=sample_resume,
            cover_letter_text=sample_cover_letter,
            candidate_skills=["python", "langchain", "rag", "fastapi"],
        )

        assert isinstance(report, QualityReport)
        assert 0 <= report.overall_score <= 100
        assert report.recommendation in ["apply", "review", "do_not_apply"]

    def test_good_application_scores_high(
        self, sample_job, sample_resume, sample_cover_letter
    ):
        scorer = ApplicationQualityScorer()
        report = scorer.score(
            job=sample_job,
            resume_text=sample_resume,
            cover_letter_text=sample_cover_letter,
            candidate_skills=["python", "langchain", "rag", "fastapi"],
        )

        # Good resume + cover letter should score reasonably
        assert report.overall_score >= 50

    def test_empty_resume_scores_low(self, sample_job):
        scorer = ApplicationQualityScorer()
        report = scorer.score(
            job=sample_job,
            resume_text="",
            cover_letter_text="",
            candidate_skills=[],
        )

        assert report.overall_score < 50
        assert report.recommendation != "apply"

    def test_to_dict(self, sample_job, sample_resume, sample_cover_letter):
        scorer = ApplicationQualityScorer()
        report = scorer.score(
            job=sample_job,
            resume_text=sample_resume,
            cover_letter_text=sample_cover_letter,
            candidate_skills=["python"],
        )

        d = report.to_dict()
        assert "overall_score" in d
        assert "recommendation" in d
        assert "issues" in d


class TestWritingStyleAnalyzer:
    def test_analyze_returns_profile(self):
        analyzer = WritingStyleAnalyzer()
        samples = [
            "I am a software engineer with 5 years of experience. "
            "I built production systems using Python and Go.",
            "My work focuses on machine learning infrastructure. "
            "I designed scalable pipelines that process millions of events.",
        ]
        profile = analyzer.analyze(samples)

        assert isinstance(profile, StyleProfile)
        assert profile.avg_sentence_length > 0
        assert 0 <= profile.formality_score <= 1
        assert 0 <= profile.confidence_level <= 1

    def test_empty_samples_returns_default(self):
        analyzer = WritingStyleAnalyzer()
        profile = analyzer.analyze([])

        assert isinstance(profile, StyleProfile)
        assert profile.formality_score == 0.5

    def test_formal_text_detected(self):
        analyzer = WritingStyleAnalyzer()
        samples = [
            "Furthermore, I would like to express my interest. "
            "Therefore, I believe my qualifications are suitable. "
            "Regarding the position, I have substantial experience.",
        ]
        profile = analyzer.analyze(samples)

        assert profile.formality_score > 0.5

    def test_confidence_detected(self):
        analyzer = WritingStyleAnalyzer()
        samples = [
            "I built a production system that served 10K users. "
            "I designed the architecture and led the deployment. "
            "I achieved a 40% improvement in latency.",
        ]
        profile = analyzer.analyze(samples)

        assert profile.confidence_level > 0.5

    def test_to_dict(self):
        analyzer = WritingStyleAnalyzer()
        profile = analyzer.analyze(["Test sample text."])

        d = profile.to_dict()
        assert "formality_score" in d
        assert "preferred_greeting" in d


class TestApprovalQueue:
    def test_add_and_get_document(self):
        queue = ApprovalQueue()
        doc_id = queue.add_document(
            doc_type="cover_letter",
            job_title="AI Engineer",
            company="TestCo",
            content="Test cover letter content.",
        )

        assert doc_id is not None
        entry = queue.get_document(doc_id)
        assert entry is not None
        assert entry["status"] == "pending"

    def test_approve_document(self):
        queue = ApprovalQueue()
        doc_id = queue.add_document(
            doc_type="resume",
            job_title="ML Engineer",
            company="AILab",
            content="Test resume content.",
        )

        result = queue.approve(doc_id, notes="Looks good")
        assert result is True

        entry = queue.get_document(doc_id)
        assert entry["status"] == "approved"
        assert entry["reviewer_notes"] == "Looks good"

    def test_reject_document(self):
        queue = ApprovalQueue()
        doc_id = queue.add_document(
            doc_type="cover_letter",
            job_title="Data Scientist",
            company="DataCo",
            content="Test content.",
        )

        result = queue.reject(doc_id, notes="Needs revision")
        assert result is True

        entry = queue.get_document(doc_id)
        assert entry["status"] == "rejected"

    def test_get_pending(self, tmp_path):
        # Use a fresh queue for this test
        queue = ApprovalQueue()
        # Clear existing index
        queue._save_index([])

        id1 = queue.add_document(
            doc_type="resume", job_title="A", company="X", content="a"
        )
        id2 = queue.add_document(
            doc_type="resume", job_title="B", company="Y", content="b"
        )

        # Approve one
        queue.approve(id1)

        pending = queue.get_pending()
        assert len(pending) == 1
        assert pending[0]["id"] == id2

        # Restore clean state
        queue._save_index([])

    def test_get_content(self):
        queue = ApprovalQueue()
        doc_id = queue.add_document(
            doc_type="resume",
            job_title="Test",
            company="TestCo",
            content="Hello World Content",
        )

        content = queue.get_content(doc_id)
        assert content == "Hello World Content"

    def test_get_stats(self):
        queue = ApprovalQueue()
        id1 = queue.add_document(
            doc_type="resume", job_title="A", company="X", content="a"
        )
        id2 = queue.add_document(
            doc_type="resume", job_title="B", company="Y", content="b"
        )
        queue.approve(id1)

        stats = queue.get_stats()
        assert stats["total"] >= 2
        assert stats["approved"] >= 1
