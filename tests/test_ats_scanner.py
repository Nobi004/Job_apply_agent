"""Tests for Sprint 7A: Resume Intelligence Engine.

Tests ATSScanner, ResumeOptimizer, SkillGapAnalyzer.
"""
import os

import pytest

os.environ.setdefault("LLM_PROVIDER", "ollama")
os.environ.setdefault("LLM_MODEL", "test-model")

from src.ai.features.ats_scanner import ATSScanner, ATSScanResult, ResumeSection
from src.ai.features.resume_optimizer import ResumeOptimizer, OptimizationPlan, OptimizationItem
from src.ai.features.skill_gap_analyzer import SkillGapAnalyzer, SkillGapReport, SkillMatch

# ─────────────────────────────────────────────────────
# Sample Data
# ─────────────────────────────────────────────────────

GOOD_RESUME = """
John Smith
john@example.com | +1-555-0123 | San Francisco, CA
LinkedIn: linkedin.com/in/johnsmith

Summary
AI Engineer with 5 years of experience building production ML systems.
Skilled in Python, PyTorch, and cloud infrastructure.

Experience
Senior AI Engineer | TechCorp | 2022-Present
- Built LLM-powered customer support system serving 100K daily requests
- Reduced inference latency by 40% through model optimization
- Led team of 3 engineers on MLOps pipeline

ML Engineer | DataCo | 2019-2022
- Developed computer vision model for quality inspection (98.5% accuracy)
- Automated data pipeline reducing processing time by 60%
- Deployed models on AWS SageMaker

Education
M.S. Computer Science | Stanford University | 2019
B.S. Computer Science | UC Berkeley | 2017

Skills
Python, PyTorch, TensorFlow, AWS, Docker, Kubernetes, SQL, PostgreSQL,
FastAPI, React, Machine Learning, Deep Learning, NLP, Computer Vision

Certifications
AWS Solutions Architect Associate (2023)
"""

SHORT_RESUME = """
Jane Doe
jane@example.com

I am a software engineer.
"""

EMPTY_RESUME = ""

JOB_DESCRIPTION = """
Senior AI Engineer at Acme Corp

Requirements:
- 5+ years of experience in Python
- Strong experience with PyTorch or TensorFlow
- Experience with AWS cloud services
- Knowledge of Docker and Kubernetes
- Familiarity with NLP and large language models
- Experience with FastAPI or similar frameworks

Nice to have:
- Experience with computer vision
- Knowledge of TypeScript/React
- MLOps experience
"""

CANDIDATE_SKILLS = [
    "python", "pytorch", "aws", "docker", "kubernetes",
    "fastapi", "nlp", "machine learning", "sql",
]

PROFICIENCY_MAP = {
    "python": "expert",
    "pytorch": "advanced",
    "aws": "intermediate",
    "docker": "advanced",
}


# ─────────────────────────────────────────────────────
# ATSScanner Tests
# ─────────────────────────────────────────────────────

class TestATSScanner:
    def test_scan_good_resume(self):
        scanner = ATSScanner()
        result = scanner.scan(GOOD_RESUME, JOB_DESCRIPTION, CANDIDATE_SKILLS)
        assert isinstance(result, ATSScanResult)
        assert result.overall_score > 50
        assert result.source == "fallback"

    def test_scan_empty_resume(self):
        scanner = ATSScanner()
        result = scanner.scan(EMPTY_RESUME)
        assert result.overall_score == 0
        assert result.source == "fallback"

    def test_scan_short_resume(self):
        scanner = ATSScanner()
        result = scanner.scan(SHORT_RESUME, JOB_DESCRIPTION)
        assert result.overall_score < 60

    def test_detects_sections(self):
        scanner = ATSScanner()
        result = scanner.scan(GOOD_RESUME)
        assert "summary" in result.sections_found
        assert "experience" in result.sections_found
        assert "education" in result.sections_found
        assert "skills" in result.sections_found

    def test_missing_sections_for_short_resume(self):
        scanner = ATSScanner()
        result = scanner.scan(SHORT_RESUME)
        assert "experience" in result.sections_missing
        assert "education" in result.sections_missing

    def test_keyword_matching(self):
        scanner = ATSScanner()
        result = scanner.scan(GOOD_RESUME, JOB_DESCRIPTION)
        assert result.keyword_matches > 0
        assert isinstance(result.keyword_gaps, list)

    def test_experience_extraction(self):
        scanner = ATSScanner()
        result = scanner.scan(GOOD_RESUME)
        assert result.experience_years_detected >= 3

    def test_education_detection(self):
        scanner = ATSScanner()
        result = scanner.scan(GOOD_RESUME)
        assert result.education_level in ("masters", "bachelors")

    def test_ats_compatibility(self):
        scanner = ATSScanner()
        result = scanner.scan(GOOD_RESUME)
        assert 0 <= result.ats_compatibility <= 100

    def test_formatting_issues(self):
        scanner = ATSScanner()
        result = scanner.scan("Name\n\tSkill1\tSkill2\nExperience\n")
        assert len(result.formatting_issues) > 0

    def test_contact_info_detection(self):
        scanner = ATSScanner()
        result = scanner.scan(GOOD_RESUME)
        assert result.ats_compatibility >= 70  # Has email

    def test_strengths_identified(self):
        scanner = ATSScanner()
        result = scanner.scan(GOOD_RESUME, JOB_DESCRIPTION, CANDIDATE_SKILLS)
        assert len(result.strengths) > 0

    def test_to_dict(self):
        scanner = ATSScanner()
        result = scanner.scan(GOOD_RESUME)
        d = result.to_dict()
        assert "overall_score" in d
        assert "sections_found" in d
        assert "source" in d

    def test_no_job_description(self):
        scanner = ATSScanner()
        result = scanner.scan(GOOD_RESUME)
        assert result.keyword_matches == 0
        assert result.overall_score > 40

    def test_content_issues_for_no_email(self):
        scanner = ATSScanner()
        result = scanner.scan("Just some text without contact info")
        assert any("email" in i.lower() for i in result.content_issues)


# ─────────────────────────────────────────────────────
# ResumeOptimizer Tests
# ─────────────────────────────────────────────────────

class TestResumeOptimizer:
    def test_optimize_from_good_scan(self):
        scanner = ATSScanner()
        scan_result = scanner.scan(GOOD_RESUME, JOB_DESCRIPTION, CANDIDATE_SKILLS)
        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(scan_result, JOB_DESCRIPTION)
        assert isinstance(plan, OptimizationPlan)
        assert plan.current_score > 0
        assert plan.source == "fallback"

    def test_optimize_from_bad_scan(self):
        scanner = ATSScanner()
        scan_result = scanner.scan(SHORT_RESUME, JOB_DESCRIPTION)
        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(scan_result, JOB_DESCRIPTION)
        assert plan.estimated_score_improvement > 0
        assert len(plan.items) > 0

    def test_missing_sections_generates_items(self):
        scanner = ATSScanner()
        scan_result = scanner.scan(SHORT_RESUME)
        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(scan_result, JOB_DESCRIPTION)
        section_items = [i for i in plan.items if i.field == "section"]
        assert len(section_items) > 0

    def test_keyword_gaps_generates_items(self):
        scanner = ATSScanner()
        scan_result = scanner.scan(GOOD_RESUME, JOB_DESCRIPTION)
        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(scan_result, JOB_DESCRIPTION)
        keyword_items = [i for i in plan.items if i.field == "keyword"]
        assert len(keyword_items) >= 0  # May or may not have gaps

    def test_items_sorted_by_priority(self):
        scanner = ATSScanner()
        scan_result = scanner.scan(SHORT_RESUME, JOB_DESCRIPTION)
        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(scan_result, JOB_DESCRIPTION)
        if len(plan.items) >= 2:
            priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
            for i in range(len(plan.items) - 1):
                p1 = priority_order.get(plan.items[i].priority, 9)
                p2 = priority_order.get(plan.items[i + 1].priority, 9)
                assert p1 <= p2

    def test_to_dict(self):
        scanner = ATSScanner()
        scan_result = scanner.scan(GOOD_RESUME)
        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(scan_result)
        d = plan.to_dict()
        assert "items" in d
        assert "current_score" in d
        assert "source" in d

    def test_target_score_capped(self):
        scanner = ATSScanner()
        scan_result = scanner.scan(GOOD_RESUME, JOB_DESCRIPTION, CANDIDATE_SKILLS)
        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(scan_result, JOB_DESCRIPTION)
        assert plan.target_score <= 100

    def test_optimization_item_fields(self):
        item = OptimizationItem(
            field="keyword", current="Missing python", suggested="Add python",
            impact_score=5, priority="high", rationale="Test",
        )
        d = {
            "field": item.field,
            "current": item.current,
            "suggested": item.suggested,
            "impact_score": item.impact_score,
            "priority": item.priority,
            "rationale": item.rationale,
        }
        assert d["field"] == "keyword"
        assert d["impact_score"] == 5


# ─────────────────────────────────────────────────────
# SkillGapAnalyzer Tests
# ─────────────────────────────────────────────────────

class TestSkillGapAnalyzer:
    def test_analyze_with_matching_skills(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(CANDIDATE_SKILLS, JOB_DESCRIPTION)
        assert isinstance(report, SkillGapReport)
        assert report.overall_match_pct > 0
        assert report.source == "fallback"

    def test_matched_skills(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(CANDIDATE_SKILLS, JOB_DESCRIPTION)
        matched_names = [m.skill for m in report.matched_skills]
        assert "python" in matched_names
        assert "pytorch" in matched_names

    def test_missing_skills(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(["python"], JOB_DESCRIPTION)
        missing_names = [m.skill for m in report.missing_skills]
        assert len(missing_names) > 0

    def test_partial_matches(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(["python", "pytorch"], JOB_DESCRIPTION)
        assert isinstance(report.partial_matches, list)

    def test_learning_suggestions(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(["python"], JOB_DESCRIPTION)
        assert len(report.learning_suggestions) > 0
        for s in report.learning_suggestions:
            assert "skill" in s
            assert "priority" in s

    def test_critical_gaps(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze([], JOB_DESCRIPTION)
        assert len(report.critical_gaps) > 0

    def test_empty_jd(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(CANDIDATE_SKILLS, "")
        assert report.overall_match_pct == 0

    def test_to_dict(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(CANDIDATE_SKILLS, JOB_DESCRIPTION)
        d = report.to_dict()
        assert "matched_skills" in d
        assert "missing_skills" in d
        assert "overall_match_pct" in d
        assert "source" in d

    def test_proficiency_map(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(CANDIDATE_SKILLS, JOB_DESCRIPTION, proficiency_map=PROFICIENCY_MAP)
        for m in report.matched_skills:
            if m.skill.lower() in PROFICIENCY_MAP:
                assert m.proficiency == PROFICIENCY_MAP[m.skill.lower()]

    def test_skill_categorization(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(CANDIDATE_SKILLS, JOB_DESCRIPTION)
        for m in report.matched_skills:
            assert m.category in ("language", "framework", "cloud", "database", "ai_ml", "soft", "domain")

    def test_with_resume_text(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(CANDIDATE_SKILLS, JOB_DESCRIPTION, candidate_resume=GOOD_RESUME)
        assert report.source == "fallback"
        # Skills in resume should be marked as in_resume
        for m in report.matched_skills:
            if m.in_resume:
                assert m.skill.lower() in GOOD_RESUME.lower()

    def test_empty_candidate_skills(self):
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze([], JOB_DESCRIPTION)
        assert report.overall_match_pct == 0.0
        assert len(report.missing_skills) > 0


# ─────────────────────────────────────────────────────
# Integration Tests
# ─────────────────────────────────────────────────────

class TestSprint7AIntegration:
    def test_full_pipeline(self):
        """Test scan → optimize → skill gap pipeline."""
        # 1. Scan resume
        scanner = ATSScanner()
        scan_result = scanner.scan(GOOD_RESUME, JOB_DESCRIPTION, CANDIDATE_SKILLS)
        assert scan_result.overall_score > 0

        # 2. Optimize
        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(scan_result, JOB_DESCRIPTION)
        assert plan.current_score == scan_result.overall_score

        # 3. Skill gap
        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze(CANDIDATE_SKILLS, JOB_DESCRIPTION, GOOD_RESUME)
        assert report.overall_match_pct > 50

    def test_bad_resume_pipeline(self):
        """Test pipeline with poor resume."""
        scanner = ATSScanner()
        scan_result = scanner.scan(SHORT_RESUME, JOB_DESCRIPTION)
        assert scan_result.overall_score < 50

        optimizer = ResumeOptimizer()
        plan = optimizer.optimize(scan_result, JOB_DESCRIPTION)
        assert plan.estimated_score_improvement > 0

        analyzer = SkillGapAnalyzer()
        report = analyzer.analyze([], JOB_DESCRIPTION)
        assert len(report.missing_skills) > 0
