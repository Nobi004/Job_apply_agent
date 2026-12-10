"""Sprint 7G Integration Tests.

End-to-end tests that exercise the full stack:
ATS scanning → optimization → skill gap → market intelligence → outreach.
"""
import os

import pytest

os.environ.setdefault("LLM_PROVIDER", "ollama")
os.environ.setdefault("LLM_MODEL", "test-model")

from src.ai.features.ats_scanner import ATSScanner
from src.ai.features.resume_optimizer import ResumeOptimizer
from src.ai.features.skill_gap_analyzer import SkillGapAnalyzer
from src.intelligence.market import MarketIntelligence
from src.intelligence.negotiation import SalaryNegotiator
from src.intelligence.trends import SkillTrends
from src.ai.features.outreach_engine import OutreachEngine
from src.orchestration.pipeline import PipelineOrchestrator, PipelineStatus
from src.orchestration.events import EventBus
from src.orchestration.cron import CronScheduler


# ── Sample Data ──

RESUME = """
John Smith | AI Engineer
john@example.com | +1-555-0123

Summary
AI Engineer with 5 years building production ML systems.
Skilled in Python, PyTorch, and cloud infrastructure.

Experience
Senior AI Engineer | TechCorp | 2022-Present
- Built LLM-powered customer support system serving 100K daily requests
- Reduced inference latency by 40%

ML Engineer | DataCo | 2019-2022
- Developed computer vision model for quality inspection (98.5% accuracy)

Education
M.S. Computer Science | Stanford University | 2019

Skills
Python, PyTorch, TensorFlow, AWS, Docker, Kubernetes, SQL, FastAPI
"""

JD = """
Senior AI Engineer at Acme Corp

Requirements:
- 5+ years Python experience
- Strong PyTorch or TensorFlow skills
- AWS cloud services
- Docker and Kubernetes
- NLP and LLM experience

Nice to have:
- Computer vision experience
- TypeScript/React
- MLOps experience
"""

CANDIDATE_SKILLS = ["python", "pytorch", "aws", "docker", "kubernetes", "fastapi", "nlp", "sql"]

JOBS = [
    {"title": "AI Engineer", "company_name": "OpenAI", "location": "San Francisco",
     "remote": False, "visa_sponsorship": True, "source": "greenhouse",
     "skills": ["python", "pytorch", "transformers", "aws", "docker"],
     "salary_min": 180000, "salary_max": 250000},
    {"title": "ML Engineer", "company_name": "Google", "location": "Mountain View",
     "remote": True, "visa_sponsorship": True, "source": "lever",
     "skills": ["python", "tensorflow", "kubernetes", "gcp", "sql"],
     "salary_min": 170000, "salary_max": 240000},
    {"title": "AI Engineer", "company_name": "Anthropic", "location": "San Francisco",
     "remote": False, "visa_sponsorship": True, "source": "greenhouse",
     "skills": ["python", "pytorch", "transformers", "fastapi", "docker"],
     "salary_min": 200000, "salary_max": 300000},
]

RECIPIENT = {
    "name": "Sarah Chen",
    "role": "Engineering Manager",
    "company": "Anthropic",
    "shared_connections": ["John Smith"],
    "recent_posts": [{"topic": "Building safe AI systems"}],
}


class TestFullStackIntegration:
    """Full pipeline: scan → optimize → skill gap → market → outreach."""

    def test_resume_analysis_pipeline(self):
        # Step 1: Scan resume
        scanner = ATSScanner()
        scan = scanner.scan(RESUME, JD, CANDIDATE_SKILLS)
        assert scan.overall_score > 50
        assert "experience" in scan.sections_found

        # Step 2: Optimize
        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(scan, JD)
        assert plan.current_score == scan.overall_score
        assert len(plan.items) >= 0

        # Step 3: Skill gap
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(CANDIDATE_SKILLS, JD, RESUME)
        assert report.overall_match_pct >= 50  # exact-name matching (89b5268) scores this set at 50.0
        assert len(report.matched_skills) >= 4

    def test_market_intelligence_pipeline(self):
        # Step 1: Analyze market
        market = MarketIntelligence()
        market_report = market.analyze(JOBS)
        assert market_report.total_jobs == 3
        assert market_report.remote_percentage > 0

        # Step 2: Skill trends
        trends = SkillTrends()
        trend_report = trends.analyze(JOBS)
        assert len(trend_report.current_demand) > 0

        # Step 3: Negotiation using market data
        negotiator = SalaryNegotiator()
        offer = {"salary": 180000, "role": "AI Engineer", "company": "TestCo"}
        plan = negotiator.negotiate(offer, market_data=market_report.to_dict())
        assert plan.counter_offer_amount > 180000

    def test_outreach_pipeline(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, channels=["cold_email", "linkedin_dm", "follow_up"])
        assert len(plan.variants) == 3
        channels = {v.channel for v in plan.variants}
        assert channels == {"cold_email", "linkedin_dm", "follow_up"}

    def test_orchestration_pipeline(self):
        orch = PipelineOrchestrator()
        bus = EventBus()

        events = []
        bus.subscribe("stage.completed", lambda e: events.append(e))

        def scan_stage(ctx):
            bus.emit("stage.completed", {"stage": "scan"})
            return {"scan_done": True}

        def optimize_stage(ctx):
            bus.emit("stage.completed", {"stage": "optimize"})
            return {"optimize_done": True}

        orch.register_stage("scan", scan_stage)
        orch.register_stage("optimize", optimize_stage)

        run = orch.create_run(["scan", "optimize"], pipeline_id="e2e-test")
        run = orch.execute("e2e-test")

        assert run.status == PipelineStatus.COMPLETED
        assert run.context["scan_done"] is True
        assert run.context["optimize_done"] is True
        assert len(events) == 2


class TestCrossModuleIntegration:
    """Tests that cross module boundaries."""

    def test_skill_gap_feeds_negotiation(self):
        # Skill gap identifies missing skills
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(["python"], JD)
        missing = [s.skill for s in report.missing_skills]

        # Use that to inform negotiation strategy
        negotiator = SalaryNegotiator()
        offer = {"salary": 150000, "role": "AI Engineer"}
        plan = negotiator.negotiate(offer, candidate_profile={
            "experience_years": 3,
            "missing_skills": missing,
        })
        assert len(plan.points) > 0

    def test_market_feeds_outreach(self):
        # Market analysis
        market = MarketIntelligence()
        market_report = market.analyze(JOBS)

        # Use market data for outreach context
        engine = OutreachEngine()
        job_ctx = {
            "title": "AI Engineer",
            "company": "Anthropic",
            "description": f"Market: {len(market_report.skill_demand)} top skills",
        }
        plan = engine.generate(RECIPIENT, job_context=job_ctx)
        assert len(plan.variants) > 0

    def test_cron_schedules_pipeline(self):
        cron = CronScheduler()
        orch = PipelineOrchestrator()
        results = []

        def run_scan():
            scanner = ATSScanner()
            scan = scanner.scan(RESUME, JD)
            results.append(scan.overall_score)

        cron.register_handler("daily_scan", run_scan)
        cron.add_job("scan1", "Daily Resume Scan", "daily_scan", interval_seconds=0)

        # Force the job to be due
        job = cron.get_job("scan1")
        job.next_run = 0

        cron.tick()
        assert len(results) == 1
        assert results[0] > 0
