"""Tests for Phase 6.7 — PackageAssembler."""
import os
os.environ["TESTING"] = "1"

from src.intelligence.package_assembler import PackageAssembler
from src.intelligence.application_package import ApplicationPackage


class TestPackageAssembler:
    def _make_assembler(self):
        profile = {
            "candidate_id": 1,
            "name": "Test User",
            "first_name": "Test",
            "last_name": "User",
            "current_title": "AI Engineer",
            "years_experience": "3",
            "email": "test@example.com",
            "phone": "+1234567890",
            "location": "Remote",
        }
        skills = ["python", "pytorch", "aws", "docker"]
        prefs = {"requires_sponsorship": True, "remote_only": False}
        return PackageAssembler(profile, skills, prefs)

    def test_assemble_returns_package(self):
        a = self._make_assembler()
        job = {"id": 1, "title": "ML Engineer", "company": "Acme", "description": "Python, PyTorch"}
        pkg = a.assemble(job)
        assert isinstance(pkg, ApplicationPackage)
        assert pkg.job_id == 1

    def test_assemble_sets_strategy(self):
        a = self._make_assembler()
        job = {"id": 1, "title": "ML Engineer", "company": "Acme", "description": "Python"}
        pkg = a.assemble(job)
        assert "resume_variant" in pkg.strategy
        assert "cover_letter_style" in pkg.strategy

    def test_assemble_generates_cover_letter(self):
        a = self._make_assembler()
        job = {"id": 1, "title": "ML Engineer", "company": "Acme", "description": "Python"}
        pkg = a.assemble(job)
        assert len(pkg.cover_letter_text) > 0
        assert "Acme" in pkg.cover_letter_text

    def test_assemble_populates_screening(self):
        a = self._make_assembler()
        job = {"id": 1, "title": "ML Engineer", "company": "Acme", "description": "Python"}
        pkg = a.assemble(job)
        assert "first_name" in pkg.screening_answers
        assert "email" in pkg.screening_answers

    def test_assemble_rich_form_data(self):
        a = self._make_assembler()
        job = {"id": 1, "title": "ML Engineer", "company": "Acme", "description": "Python"}
        pkg = a.assemble(job)
        assert "resume_text" in pkg.form_data
        assert "cover_letter_text" in pkg.form_data
        assert "job_context" in pkg.form_data
        assert "match_summary" in pkg.form_data
        assert pkg.form_data["job_context"]["company"] == "Acme"

    def test_assemble_validates(self):
        a = self._make_assembler()
        job = {"id": 1, "title": "ML Engineer", "company": "Acme", "description": "Python"}
        pkg = a.assemble(job)
        assert pkg.status in ("validated", "needs_review")
        assert isinstance(pkg.quality_score, float)

    def test_assemble_with_form_fields(self):
        a = self._make_assembler()
        job = {"id": 1, "title": "ML Engineer", "company": "Acme", "description": "Python"}
        fields = [
            {"name": "custom_q", "label": "Why this company?", "type": "text"},
        ]
        pkg = a.assemble(job, form_fields=fields)
        assert "custom_q" in pkg.screening_flags[0] or pkg.screening_answers.get("custom_q", "") == ""

    def test_assemble_with_match_report(self):
        a = self._make_assembler()
        job = {"id": 1, "title": "ML Engineer", "company": "Acme", "description": "Python"}
        match_report = {"score": 85.0, "recommendation": "APPLY"}
        pkg = a.assemble(job, match_report=match_report)
        assert pkg.form_data["match_summary"]["score"] == 85.0

    def test_resume_text_populated(self):
        a = self._make_assembler()
        job = {"id": 1, "title": "ML Engineer", "company": "Acme", "description": "Python"}
        pkg = a.assemble(job)
        assert len(pkg.resume_text) > 0

    def test_package_to_dict(self):
        a = self._make_assembler()
        job = {"id": 1, "title": "ML Engineer", "company": "Acme", "description": "Python"}
        pkg = a.assemble(job)
        d = pkg.to_dict()
        assert "job_id" in d
        assert "form_data" in d
        assert "screening_answers" in d
