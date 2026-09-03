"""Tests for Phase 6.2 — Application Planner."""
import os
os.environ["TESTING"] = "1"

from src.intelligence.application_planner import ApplicationPlanner


class TestApplicationPlanner:
    def _make_planner(self, **overrides):
        profile = {"current_title": "AI Engineer", "years_experience": "3", **overrides}
        skills = ["python", "pytorch", "aws", "docker"]
        prefs = {"requires_sponsorship": True, "remote_only": False}
        return ApplicationPlanner(profile, skills, prefs)

    def test_returns_strategy(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python, PyTorch", "company": "Acme"}
        strategy = p.plan(job)
        assert strategy.resume_variant in ("standard", "senior", "entry_level")
        assert strategy.cover_letter_style in ("evidence", "ai")
        assert strategy.priority in ("high", "normal", "low")

    def test_senior_job_with_senior_experience(self):
        p = self._make_planner(years_experience="7")
        job = {"title": "Senior ML Engineer", "description": "Python", "company": "X"}
        strategy = p.plan(job)
        assert strategy.resume_variant == "senior"

    def test_senior_job_with_junior_experience(self):
        p = self._make_planner(years_experience="1")
        job = {"title": "Staff Engineer", "description": "Python", "company": "X"}
        strategy = p.plan(job)
        assert strategy.resume_variant == "standard"

    def test_entry_level_job(self):
        p = self._make_planner(years_experience="0")
        job = {"title": "Junior Python Developer", "description": "Python", "company": "X"}
        strategy = p.plan(job)
        assert strategy.resume_variant == "entry_level"

    def test_evidence_cover_letter_when_coverage_high(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        evidence = {"overall_coverage": 65.0}
        strategy = p.plan(job, evidence_mapping=evidence)
        assert strategy.cover_letter_style == "evidence"

    def test_ai_cover_letter_when_coverage_low(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        evidence = {"overall_coverage": 15.0}
        strategy = p.plan(job, evidence_mapping=evidence)
        assert strategy.cover_letter_style == "ai"

    def test_high_priority_for_high_match(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        match_report = {"score": 85.0}
        strategy = p.plan(job, match_report=match_report)
        assert strategy.priority == "high"

    def test_low_priority_for_low_match(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        match_report = {"score": 40.0}
        strategy = p.plan(job, match_report=match_report)
        assert strategy.priority == "low"

    def test_low_priority_for_remote_only_when_not_remote(self):
        prefs = {"requires_sponsorship": True, "remote_only": True}
        p = ApplicationPlanner(
            {"current_title": "AI Engineer", "years_experience": "3"},
            ["python", "pytorch"],
            prefs,
        )
        job = {"title": "ML Engineer", "description": "Python", "company": "X", "remote": False}
        strategy = p.plan(job)
        assert strategy.priority == "low"

    def test_low_priority_for_excluded_company(self):
        prefs = {"requires_sponsorship": True, "remote_only": False, "excluded_companies": "EvilCorp,BadCo"}
        p = ApplicationPlanner(
            {"current_title": "AI Engineer", "years_experience": "3"},
            ["python"],
            prefs,
        )
        job = {"title": "ML Engineer", "description": "Python", "company": "EvilCorp"}
        strategy = p.plan(job)
        assert strategy.priority == "low"

    def test_emphasis_from_matched_requirements(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        match_report = {
            "score": 75,
            "matched_requirements": [
                {"skill_name": "Python", "strength": "strong"},
                {"skill_name": "Docker", "strength": "weak"},
            ],
        }
        strategy = p.plan(job, match_report=match_report)
        assert "highlight_Python" in strategy.emphasis_areas
        assert "highlight_Docker" not in strategy.emphasis_areas

    def test_emphasis_addresses_gaps_when_risks_present(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        match_report = {"score": 75, "risks": ["Missing Kubernetes experience"]}
        strategy = p.plan(job, match_report=match_report)
        assert "address_gaps" in strategy.emphasis_areas

    def test_screening_evidence_when_coverage_high(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        evidence = {"overall_coverage": 70.0}
        strategy = p.plan(job, evidence_mapping=evidence)
        assert strategy.screening_approach == "evidence"

    def test_screening_hybrid_when_coverage_medium(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        evidence = {"overall_coverage": 30.0}
        strategy = p.plan(job, evidence_mapping=evidence)
        assert strategy.screening_approach == "hybrid"

    def test_screening_ai_when_coverage_low(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        evidence = {"overall_coverage": 5.0}
        strategy = p.plan(job, evidence_mapping=evidence)
        assert strategy.screening_approach == "ai"

    def test_to_dict(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        strategy = p.plan(job)
        d = strategy.to_dict()
        assert "resume_variant" in d
        assert "cover_letter_style" in d
        assert "reasoning" in d
        assert len(d["reasoning"]) > 0

    def test_evidence_coverage_calculated_from_counts(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        evidence = {"covered_count": 6, "uncovered_count": 2}
        strategy = p.plan(job, evidence_mapping=evidence)
        assert strategy.cover_letter_style == "evidence"

    def test_no_match_report_uses_defaults(self):
        p = self._make_planner()
        job = {"title": "ML Engineer", "description": "Python", "company": "X"}
        strategy = p.plan(job)
        assert strategy.priority == "low"
        assert strategy.emphasis_areas == ["general_fit"]
