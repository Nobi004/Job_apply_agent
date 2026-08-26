"""Tests for the Job Intelligence Engine."""
import pytest
from src.matching.fit_scorer import JobFitScorer, FitBreakdown
from src.matching.explainer import JobExplainer
from src.matching.priority import ApplicationPriorityCalculator


@pytest.fixture
def candidate_profile():
    return {
        "title": "AI Engineer",
        "years_experience": 1.5,
        "requires_sponsorship": True,
        "location": "Dhaka, Bangladesh",
        "summary": "AI Engineer with production experience in LLM applications and agentic systems.",
    }


@pytest.fixture
def candidate_skills():
    return ["python", "langchain", "langgraph", "rag", "fastapi", "docker", "pytorch"]


@pytest.fixture
def sample_job():
    return {
        "title": "AI Engineer — LLM Systems",
        "company": "TechStartup Inc",
        "description": "We are looking for an AI Engineer to build production LLM applications. "
        "Required: Python, LangChain, RAG. Experience with agentic AI systems a plus. "
        "Remote position. Startup environment.",
        "location": "Remote",
        "remote": True,
        "salary_min": 90000,
        "salary_max": 120000,
        "tags": "python,langchain,llm,remote",
        "min_experience_years": 2,
        "seniority_level": "mid",
    }


class TestJobFitScorer:
    def test_scoring_returns_fit_breakdown(self, candidate_profile, candidate_skills, sample_job):
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        result = scorer.score(sample_job)

        assert isinstance(result, FitBreakdown)
        assert 0 <= result.total <= 100
        assert isinstance(result.strengths, list)
        assert isinstance(result.risks, list)

    def test_strong_fit_scores_high(self, candidate_profile, candidate_skills, sample_job):
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        result = scorer.score(sample_job)

        # AI Engineer with matching skills + remote = should score reasonably
        assert result.total >= 50

    def test_weak_fit_scores_low(self, candidate_profile, candidate_skills):
        weak_job = {
            "title": "Marketing Manager",
            "company": "Ad Agency",
            "description": "Social media marketing, content strategy, brand management.",
            "location": "New York",
            "remote": False,
            "tags": "marketing,social media",
            "seniority_level": "senior",
        }
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        result = scorer.score(weak_job)

        assert result.total < 50

    def test_skill_fit_uses_description(self, candidate_profile, candidate_skills):
        job = {
            "title": "ML Engineer",
            "company": "AI Lab",
            "description": "Python, PyTorch, FastAPI, Docker required.",
            "tags": "python,pytorch,fastapi,docker",
        }
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        result = scorer.score(job)

        assert result.skill_fit > 50

    def test_remote_bonus(self, candidate_profile, candidate_skills):
        remote_job = {
            "title": "AI Engineer",
            "company": "Remote Co",
            "description": "Build AI systems.",
            "remote": True,
        }
        non_remote_job = {
            "title": "AI Engineer",
            "company": "Office Co",
            "description": "Build AI systems.",
            "remote": False,
            "location": "New York",
        }
        scorer = JobFitScorer(candidate_profile, candidate_skills)

        remote_result = scorer.score(remote_job)
        non_remote_result = scorer.score(non_remote_job)

        assert remote_result.location_fit > non_remote_result.location_fit

    def test_strengths_populated(self, candidate_profile, candidate_skills, sample_job):
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        result = scorer.score(sample_job)

        # Should have at least one strength for a reasonable job
        assert len(result.strengths) > 0

    def test_to_dict(self, candidate_profile, candidate_skills, sample_job):
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        result = scorer.score(sample_job)

        d = result.to_dict()
        assert "total" in d
        assert "strengths" in d
        assert "risks" in d
        assert isinstance(d["total"], float)


class TestJobExplainer:
    def test_explain_returns_string(self, candidate_profile, candidate_skills, sample_job):
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        fit = scorer.score(sample_job)
        explainer = JobExplainer()

        result = explainer.explain(sample_job, fit)

        assert isinstance(result, str)
        assert "/100" in result
        assert "Recommendation:" in result

    def test_explain_short(self, candidate_profile, candidate_skills, sample_job):
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        fit = scorer.score(sample_job)
        explainer = JobExplainer()

        result = explainer.explain_short(sample_job, fit)

        assert isinstance(result, str)
        assert "/100" in result
        assert sample_job["company"] in result

    def test_high_score_recommends_apply(self, candidate_profile, candidate_skills, sample_job):
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        fit = scorer.score(sample_job)
        explainer = JobExplainer()

        result = explainer.explain(sample_job, fit)

        # For a decent match, should recommend applying
        if fit.total >= 70:
            assert "APPLY" in result


class TestApplicationPriorityCalculator:
    def test_calculate_returns_priority(self, candidate_profile, candidate_skills, sample_job):
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        fit = scorer.score(sample_job)
        calc = ApplicationPriorityCalculator()

        result = calc.calculate(fit, sample_job)

        assert 0 <= result.final_priority <= 100
        assert result.tier in ["exceptional", "strong", "good", "consider", "skip"]

    def test_exceptional_tier_for_great_match(self):
        calc = ApplicationPriorityCalculator()
        fit = FitBreakdown(
            role_fit=95, skill_fit=90, experience_fit=90,
            seniority_fit=85, location_fit=95, compensation_fit=80,
            domain_fit=85, company_fit=80, sponsorship_fit=90,
            career_growth=80, total=88.0,
        )
        job = {
            "title": "AI Engineer",
            "company": "Great Co",
            "description": "Build AI systems. Competitive salary. Growth.",
            "remote": True,
            "salary_min": 100000,
            "salary_max": 150000,
        }

        result = calc.calculate(fit, job)
        assert result.tier in ["exceptional", "strong"]

    def test_to_dict(self, candidate_profile, candidate_skills, sample_job):
        scorer = JobFitScorer(candidate_profile, candidate_skills)
        fit = scorer.score(sample_job)
        calc = ApplicationPriorityCalculator()

        result = calc.calculate(fit, sample_job)
        d = result.to_dict()

        assert "final_priority" in d
        assert "tier" in d
