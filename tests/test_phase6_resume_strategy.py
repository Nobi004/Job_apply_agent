"""Tests for Phase 6.3 — Resume Strategy."""
import os
os.environ["TESTING"] = "1"

from src.intelligence.resume_strategy import ResumeStrategy, ResumeData


class TestResumeData:
    def test_default_values(self):
        r = ResumeData()
        assert r.variant == "standard"
        assert r.skills == []

    def test_to_dict(self):
        r = ResumeData(title="ML Engineer", variant="senior", highlights=["test"])
        d = r.to_dict()
        assert d["title"] == "ML Engineer"
        assert d["variant"] == "senior"
        assert "test" in d["highlights"]


class TestResumeStrategy:
    def _make_strategy(self):
        profile = {
            "current_title": "AI Engineer",
            "years_experience": "3",
            "name": "Test User",
            "email": "test@example.com",
        }
        skills = ["python", "pytorch", "aws", "docker", "fastapi"]
        return ResumeStrategy(profile, skills)

    def test_build_returns_resume_data(self):
        s = self._make_strategy()
        job = {"title": "ML Engineer", "description": "Python, PyTorch required"}
        result = s.build(job)
        assert isinstance(result, ResumeData)
        assert len(result.title) > 0
        assert len(result.summary) > 0

    def test_build_with_strategy(self):
        s = self._make_strategy()
        job = {"title": "Senior ML Engineer", "description": "Python, leadership"}
        strategy = {"resume_variant": "senior", "emphasis_areas": ["highlight_python", "leadership"]}
        result = s.build(job, strategy=strategy)
        assert result.variant == "senior"
        assert any("python" in h.lower() for h in result.highlights)
        assert any("leadership" in h.lower() for h in result.highlights)

    def test_build_with_evidence_summary(self):
        s = self._make_strategy()
        job = {"title": "ML Engineer", "description": "Python, PyTorch, AWS"}
        evidence = {
            "skills": [
                {"category": "Languages", "items": "Python, TypeScript"},
                {"category": "ML", "items": "PyTorch, TensorFlow"},
            ],
            "experiences": [
                {"company": "Acme", "role": "ML Engineer", "bullets": ["Built ML pipeline"], "is_current": True},
            ],
            "projects": [
                {"name": "RAG System", "description": "Built RAG with LangChain", "technologies": "Python, FAISS"},
            ],
        }
        result = s.build(job, evidence_summary=evidence)
        assert len(result.skills) > 0
        assert len(result.experiences) > 0

    def test_build_without_evidence_uses_defaults(self):
        s = self._make_strategy()
        job = {"title": "ML Engineer", "description": "Python"}
        result = s.build(job)
        assert len(result.skills) >= 1
        assert result.skills[0]["items"]  # not empty

    def test_get_renderer_config(self):
        s = self._make_strategy()
        job = {"title": "ML Engineer", "description": "Python"}
        resume_data = s.build(job)
        config = s.get_renderer_config(resume_data)
        assert "personal" in config
        assert "skills" in config
        assert "experience" in config
        assert isinstance(config["skills"], list)

    def test_renderer_config_includes_personal_info(self):
        s = self._make_strategy()
        job = {"title": "ML Engineer", "description": "Python"}
        resume_data = s.build(job)
        config = s.get_renderer_config(resume_data)
        assert config["personal"]["name"] == "Test User"
        assert config["personal"]["email"] == "test@example.com"

    def test_emphasis_address_gaps(self):
        s = self._make_strategy()
        job = {"title": "ML Engineer", "description": "Python"}
        strategy = {"emphasis_areas": ["address_gaps"]}
        result = s.build(job, strategy=strategy)
        assert any("gap" in h.lower() for h in result.highlights)

    def test_default_highlights_when_no_emphasis(self):
        s = self._make_strategy()
        job = {"title": "ML Engineer", "description": "Python"}
        result = s.build(job)
        assert "Standard application package" in result.highlights
