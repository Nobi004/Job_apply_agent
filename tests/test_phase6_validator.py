"""Tests for Phase 6.6 — Application Validator."""
import os
os.environ["TESTING"] = "1"

from src.intelligence.application_validator import ApplicationValidator
from src.intelligence.application_package import ApplicationPackage


class TestApplicationValidator:
    def _full_package(self):
        return ApplicationPackage(
            job_id=1,
            resume_path="/data/resumes/test.docx",
            resume_text="AI Engineer with 3 years of experience in Python and ML.",
            cover_letter_path="/data/cls/test.pdf",
            cover_letter_text="Dear Hiring Manager, I am writing to express my interest...",
            screening_answers={"visa": "Yes", "relocate": "Yes"},
            form_data={"full_name": "John Doe", "email": "john@example.com"},
        )

    def test_valid_package_passes(self):
        v = ApplicationValidator()
        pkg = self._full_package()
        result = v.validate(pkg)
        assert result.passed is True
        assert len(result.issues) == 0

    def test_missing_resume_fails(self):
        v = ApplicationValidator()
        pkg = self._full_package()
        pkg.resume_path = None
        result = v.validate(pkg)
        assert result.passed is False
        assert any("Resume" in i for i in result.issues)

    def test_missing_cover_letter_fails(self):
        v = ApplicationValidator(require_cover_letter=True)
        pkg = self._full_package()
        pkg.cover_letter_path = None
        pkg.cover_letter_text = ""
        result = v.validate(pkg)
        assert result.passed is False
        assert any("Cover letter" in i for i in result.issues)

    def test_cover_letter_optional(self):
        v = ApplicationValidator(require_cover_letter=False)
        pkg = self._full_package()
        pkg.cover_letter_path = None
        pkg.cover_letter_text = ""
        result = v.validate(pkg)
        assert result.passed is True

    def test_missing_email_fails(self):
        v = ApplicationValidator()
        pkg = self._full_package()
        pkg.form_data = {"full_name": "John"}
        result = v.validate(pkg)
        assert result.passed is False
        assert any("email" in i for i in result.issues)

    def test_short_resume_warning(self):
        v = ApplicationValidator()
        pkg = self._full_package()
        pkg.resume_text = "Short"
        result = v.validate(pkg)
        assert any("short" in w.lower() for w in result.warnings)

    def test_short_cover_letter_warning(self):
        v = ApplicationValidator()
        pkg = self._full_package()
        pkg.cover_letter_text = "Hi"
        result = v.validate(pkg)
        assert any("short" in w.lower() for w in result.warnings)

    def test_screening_flags_warning(self):
        v = ApplicationValidator()
        pkg = self._full_package()
        pkg.screening_flags = ["Needs human: Why this company?"]
        result = v.validate(pkg)
        assert any("human" in w.lower() for w in result.warnings)

    def test_completeness_calculated(self):
        v = ApplicationValidator()
        pkg = self._full_package()
        result = v.validate(pkg)
        assert result.completeness == 100.0

    def test_completeness_partial(self):
        v = ApplicationValidator(require_cover_letter=False)
        pkg = ApplicationPackage(
            resume_path="/data/resumes/test.docx",
            form_data={"full_name": "John", "email": "j@j.com"},
        )
        result = v.validate(pkg)
        assert 0 < result.completeness < 100

    def test_quality_score_range(self):
        v = ApplicationValidator()
        pkg = self._full_package()
        result = v.validate(pkg)
        assert 0 <= result.quality_score <= 100

    def test_result_to_dict(self):
        v = ApplicationValidator()
        pkg = self._full_package()
        result = v.validate(pkg)
        d = result.to_dict()
        assert "passed" in d
        assert "quality_score" in d
        assert "completeness" in d

    def test_empty_package_fails(self):
        v = ApplicationValidator()
        pkg = ApplicationPackage()
        result = v.validate(pkg)
        assert result.passed is False
        assert len(result.issues) >= 2
