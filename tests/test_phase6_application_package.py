"""Tests for Phase 6.1 — Application Package data model."""
import os
os.environ["TESTING"] = "1"

from src.intelligence.application_package import (
    ApplicationPackage,
    ApplicationStrategy,
    ValidationResult,
)


class TestApplicationStrategy:
    def test_default_values(self):
        s = ApplicationStrategy()
        assert s.resume_variant == "standard"
        assert s.cover_letter_style == "evidence"
        assert s.emphasis_areas == []
        assert s.screening_approach == "evidence"
        assert s.priority == "normal"

    def test_to_dict(self):
        s = ApplicationStrategy(
            resume_variant="senior",
            emphasis_areas=["leadership", "architecture"],
            priority="high",
        )
        d = s.to_dict()
        assert d["resume_variant"] == "senior"
        assert d["emphasis_areas"] == ["leadership", "architecture"]
        assert d["priority"] == "high"

    def test_custom_values(self):
        s = ApplicationStrategy(
            cover_letter_style="ai",
            screening_approach="hybrid",
            reasoning="Low evidence coverage",
        )
        assert s.cover_letter_style == "ai"
        assert s.screening_approach == "hybrid"


class TestValidationResult:
    def test_default_not_passed(self):
        v = ValidationResult()
        assert v.passed is False
        assert v.issues == []

    def test_to_dict(self):
        v = ValidationResult(
            passed=True,
            quality_score=85.0,
            issues=["Missing cover letter"],
            warnings=["Low ATS score"],
        )
        d = v.to_dict()
        assert d["passed"] is True
        assert d["quality_score"] == 85.0
        assert "Missing cover letter" in d["issues"]
        assert "Low ATS score" in d["warnings"]


class TestApplicationPackage:
    def test_default_values(self):
        p = ApplicationPackage()
        assert p.job_id == 0
        assert p.candidate_id == 1
        assert p.status == "draft"
        assert p.validation_passed is False

    def test_to_dict(self):
        p = ApplicationPackage(
            job_id=42,
            resume_path="/data/resumes/test.docx",
            screening_answers={"visa": "yes"},
            form_data={"full_name": "Test User"},
        )
        d = p.to_dict()
        assert d["job_id"] == 42
        assert d["resume_path"] == "/data/resumes/test.docx"
        assert d["screening_answers"]["visa"] == "yes"
        assert d["form_data"]["full_name"] == "Test User"

    def test_is_ready_false_by_default(self):
        p = ApplicationPackage()
        assert p.is_ready() is False

    def test_is_ready_requires_validated_status(self):
        p = ApplicationPackage(
            resume_path="/data/resumes/test.docx",
            validation_passed=True,
            status="draft",
        )
        assert p.is_ready() is False

    def test_is_ready_requires_resume(self):
        p = ApplicationPackage(
            validation_passed=True,
            status="validated",
            resume_path=None,
        )
        assert p.is_ready() is False

    def test_is_ready_when_all_met(self):
        p = ApplicationPackage(
            job_id=1,
            resume_path="/data/resumes/test.docx",
            validation_passed=True,
            status="validated",
        )
        assert p.is_ready() is True

    def test_mark_approved(self):
        p = ApplicationPackage(
            resume_path="/data/resumes/test.docx",
            validation_passed=True,
            status="validated",
        )
        p.mark_approved()
        assert p.status == "approved"

    def test_mark_approved_wrong_status_raises(self):
        p = ApplicationPackage(status="draft")
        try:
            p.mark_approved()
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "draft" in str(e)

    def test_mark_submitted(self):
        p = ApplicationPackage(status="approved")
        p.mark_submitted()
        assert p.status == "submitted"

    def test_mark_submitted_wrong_status_raises(self):
        p = ApplicationPackage(status="draft")
        try:
            p.mark_submitted()
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "draft" in str(e)

    def test_rich_form_data(self):
        p = ApplicationPackage(
            form_data={
                "full_name": "Test User",
                "email": "test@example.com",
                "resume_text": "AI Engineer with 3 years...",
                "cover_letter_text": "Dear Hiring Manager...",
                "screening_answers": {"visa": "yes", "relocate": "maybe"},
                "job_context": {"title": "ML Engineer", "company": "Acme"},
                "match_summary": {"score": 85, "recommendation": "APPLY"},
            }
        )
        d = p.to_dict()
        assert d["form_data"]["resume_text"].startswith("AI Engineer")
        assert d["form_data"]["match_summary"]["score"] == 85
