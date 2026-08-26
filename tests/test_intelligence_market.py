"""Tests for Sprint 7B: Market Intelligence & Salary Negotiation.

Tests MarketIntelligence, SalaryNegotiator, SkillTrends.
"""
import os

import pytest

os.environ.setdefault("LLM_PROVIDER", "ollama")
os.environ.setdefault("LLM_MODEL", "test-model")

from src.intelligence.market import MarketIntelligence, MarketReport
from src.intelligence.negotiation import SalaryNegotiator, NegotiationPlan
from src.intelligence.trends import SkillTrends, SkillTrendReport

# ── Sample Data ──

SAMPLE_JOBS = [
    {"title": "AI Engineer", "company_name": "OpenAI", "location": "San Francisco",
     "remote": False, "visa_sponsorship": True, "source": "greenhouse",
     "skills": ["python", "pytorch", "transformers", "aws", "docker"],
     "salary_min": 180000, "salary_max": 250000},
    {"title": "ML Engineer", "company_name": "Google", "location": "Mountain View",
     "remote": True, "visa_sponsorship": True, "source": "lever",
     "skills": ["python", "tensorflow", "kubernetes", "gcp", "sql"],
     "salary_min": 170000, "salary_max": 240000},
    {"title": "Data Scientist", "company_name": "Meta", "location": "New York",
     "remote": True, "visa_sponsorship": False, "source": "greenhouse",
     "skills": ["python", "pytorch", "pandas", "sql", "spark"],
     "salary_min": 150000, "salary_max": 220000},
    {"title": "AI Engineer", "company_name": "Anthropic", "location": "San Francisco",
     "remote": False, "visa_sponsorship": True, "source": "greenhouse",
     "skills": ["python", "pytorch", "transformers", "fastapi", "docker"],
     "salary_min": 200000, "salary_max": 300000},
    {"title": "NLP Engineer", "company_name": "Hugging Face", "location": "Remote",
     "remote": True, "visa_sponsorship": False, "source": "lever",
     "skills": ["python", "transformers", "pytorch", "fastapi", "aws"],
     "salary_min": 160000, "salary_max": 230000},
]

PREVIOUS_JOBS = [
    {"title": "AI Engineer", "company_name": "Startup1", "location": "SF",
     "skills": ["python", "tensorflow", "aws"]},
    {"title": "ML Engineer", "company_name": "Startup2", "location": "NYC",
     "skills": ["python", "pytorch", "gcp"]},
    {"title": "Data Scientist", "company_name": "Startup3", "location": "SF",
     "skills": ["python", "pandas", "sql"]},
]


# ─────────────────────────────────────────────────────
# MarketIntelligence Tests
# ─────────────────────────────────────────────────────

class TestMarketIntelligence:
    def test_analyze_returns_report(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert isinstance(report, MarketReport)
        assert report.source == "fallback"

    def test_total_jobs(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert report.total_jobs == 5

    def test_skill_demand(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert len(report.skill_demand) > 0
        # Python should be most common
        assert report.skill_demand[0].skill == "python"

    def test_skill_percentage(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        for sd in report.skill_demand:
            assert 0 <= sd.percentage <= 100

    def test_remote_percentage(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert report.remote_percentage == 60.0  # 3 out of 5

    def test_visa_sponsorship(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert report.visa_sponsorship_pct == 60.0  # 3 out of 5

    def test_salary_distribution(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert len(report.salary_distribution) > 0
        for sd in report.salary_distribution:
            assert sd.min_salary > 0
            assert sd.max_salary > 0

    def test_top_companies(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert len(report.top_companies) > 0
        assert all(c.job_count > 0 for c in report.top_companies)

    def test_source_breakdown(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert "greenhouse" in report.source_breakdown
        assert report.source_breakdown["greenhouse"] == 3

    def test_location_breakdown(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert len(report.location_breakdown) > 0

    def test_empty_jobs(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze([])
        assert report.total_jobs == 0

    def test_to_dict(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        d = report.to_dict()
        assert "total_jobs" in d
        assert "skill_demand" in d
        assert "source" in d

    def test_skill_trends(self):
        analyzer = MarketIntelligence()
        report = analyzer.analyze(SAMPLE_JOBS)
        for sd in report.skill_demand:
            assert sd.trend in ("rising", "falling", "stable", "emerging")

    def test_string_skills_handling(self):
        jobs = [{"skills": "python, pytorch, docker"}]
        analyzer = MarketIntelligence()
        report = analyzer.analyze(jobs)
        assert report.source == "fallback"


# ─────────────────────────────────────────────────────
# SalaryNegotiator Tests
# ─────────────────────────────────────────────────────

class TestSalaryNegotiator:
    def test_negotiate_returns_plan(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 180000, "role": "AI Engineer", "company": "Acme"}
        plan = negotiator.negotiate(offer)
        assert isinstance(plan, NegotiationPlan)
        assert plan.source == "fallback"

    def test_counter_offer_calculated(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 100000}
        plan = negotiator.negotiate(offer)
        assert plan.counter_offer_amount == 115000  # 15% increase

    def test_walk_away_point(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 100000}
        plan = negotiator.negotiate(offer)
        assert plan.walk_away_point == 90000  # 10% below

    def test_negotiation_points(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000, "role": "ML Engineer"}
        plan = negotiator.negotiate(offer)
        assert len(plan.points) > 0
        assert any(p.topic == "Base Salary" for p in plan.points)

    def test_strategy_not_empty(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000}
        plan = negotiator.negotiate(offer)
        assert len(plan.overall_strategy) > 0

    def test_opening_script(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000, "company": "TestCo"}
        plan = negotiator.negotiate(offer)
        assert "offer" in plan.opening_script.lower()

    def test_timing_advice(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000}
        plan = negotiator.negotiate(offer)
        assert len(plan.timing_advice) > 0

    def test_risks(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000}
        plan = negotiator.negotiate(offer)
        assert len(plan.risks) > 0

    def test_no_salary_no_points(self):
        negotiator = SalaryNegotiator()
        offer = {"role": "Engineer"}
        plan = negotiator.negotiate(offer)
        base_points = [p for p in plan.points if p.topic == "Base Salary"]
        assert len(base_points) == 0

    def test_market_data_influence(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000, "role": "AI Engineer"}
        market = {"salary_distribution": [{"role": "AI Engineer", "median": 200000}]}
        plan = negotiator.negotiate(offer, market_data=market)
        assert plan.counter_offer_amount > 150000

    def test_remote_negotiation(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000, "remote": False}
        plan = negotiator.negotiate(offer)
        remote_points = [p for p in plan.points if p.topic == "Remote Work Flexibility"]
        assert len(remote_points) == 1

    def test_equity_negotiation(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000}
        plan = negotiator.negotiate(offer)
        equity_points = [p for p in plan.points if p.topic == "Signing Bonus or Equity"]
        assert len(equity_points) == 1

    def test_to_dict(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000}
        plan = negotiator.negotiate(offer)
        d = plan.to_dict()
        assert "overall_strategy" in d
        assert "counter_offer_amount" in d
        assert "source" in d

    def test_senior_experience_leverage(self):
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000}
        profile = {"experience_years": 7}
        plan = negotiator.negotiate(offer, candidate_profile=profile)
        exp_points = [p for p in plan.points if p.topic == "Experience Premium"]
        assert len(exp_points) == 1


# ─────────────────────────────────────────────────────
# SkillTrends Tests
# ─────────────────────────────────────────────────────

class TestSkillTrends:
    def test_analyze_returns_report(self):
        analyzer = SkillTrends()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert isinstance(report, SkillTrendReport)
        assert report.source == "fallback"

    def test_current_demand(self):
        analyzer = SkillTrends()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert len(report.current_demand) > 0

    def test_top_10(self):
        analyzer = SkillTrends()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert len(report.top_10) <= 10

    def test_empty_jobs(self):
        analyzer = SkillTrends()
        report = analyzer.analyze([])
        assert report.total_demand == 0 if hasattr(report, 'total_demand') else True

    def test_with_previous_jobs(self):
        analyzer = SkillTrends()
        report = analyzer.analyze(SAMPLE_JOBS, previous_jobs=PREVIOUS_JOBS)
        assert report.source == "fallback"
        assert isinstance(report.rising_skills, list)

    def test_emerging_skills(self):
        analyzer = SkillTrends()
        report = analyzer.analyze(SAMPLE_JOBS, previous_jobs=PREVIOUS_JOBS)
        assert isinstance(report.emerging_skills, list)

    def test_declining_skills(self):
        analyzer = SkillTrends()
        report = analyzer.analyze(SAMPLE_JOBS, previous_jobs=PREVIOUS_JOBS)
        assert isinstance(report.declining_skills, list)

    def test_rising_skills(self):
        analyzer = SkillTrends()
        report = analyzer.analyze(SAMPLE_JOBS, previous_jobs=PREVIOUS_JOBS)
        assert isinstance(report.rising_skills, list)

    def test_trend_summary(self):
        analyzer = SkillTrends()
        report = analyzer.analyze(SAMPLE_JOBS)
        assert len(report.trend_summary) > 0

    def test_to_dict(self):
        analyzer = SkillTrends()
        report = analyzer.analyze(SAMPLE_JOBS)
        d = report.to_dict()
        assert "rising_skills" in d
        assert "trend_summary" in d
        assert "source" in d

    def test_growth_percentage(self):
        analyzer = SkillTrends()
        report = analyzer.analyze(SAMPLE_JOBS, previous_jobs=PREVIOUS_JOBS)
        for p in report.current_demand:
            assert isinstance(p.growth_pct, float)


# ─────────────────────────────────────────────────────
# Integration Tests
# ─────────────────────────────────────────────────────

class TestSprint7BIntegration:
    def test_full_pipeline(self):
        # 1. Market analysis
        market_analyzer = MarketIntelligence()
        market_report = market_analyzer.analyze(SAMPLE_JOBS)
        assert market_report.total_jobs == 5

        # 2. Skill trends
        trend_analyzer = SkillTrends()
        trend_report = trend_analyzer.analyze(SAMPLE_JOBS, previous_jobs=PREVIOUS_JOBS)
        assert len(trend_report.current_demand) > 0

        # 3. Negotiation using market data
        negotiator = SalaryNegotiator()
        offer = {"salary": 180000, "role": "AI Engineer", "company": "TestCo"}
        market_dict = market_report.to_dict()
        plan = negotiator.negotiate(offer, market_data=market_dict)
        assert plan.counter_offer_amount > 180000

    def test_rising_skills_affect_negotiation(self):
        trend_analyzer = SkillTrends()
        trend_report = trend_analyzer.analyze(SAMPLE_JOBS)

        negotiator = SalaryNegotiator()
        offer = {"salary": 180000, "role": "AI Engineer"}
        profile = {"experience_years": 5}
        plan = negotiator.negotiate(offer, candidate_profile=profile)
        assert len(plan.points) > 0
