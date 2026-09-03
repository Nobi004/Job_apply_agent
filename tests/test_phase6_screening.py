"""Tests for Phase 6.5 — Screening Pipeline."""
import os
os.environ["TESTING"] = "1"

from src.intelligence.screening_pipeline import (
    ScreeningPipeline,
    ScreeningResult,
    ScreeningAnswer,
)


class TestScreeningAnswer:
    def test_to_dict(self):
        a = ScreeningAnswer(field_name="email", answer="test@test.com", source="evidence", confidence=1.0)
        d = a.to_dict()
        assert d["field_name"] == "email"
        assert d["source"] == "evidence"


class TestScreeningResult:
    def test_coverage_zero_when_no_fields(self):
        r = ScreeningResult()
        assert r.coverage == 0.0

    def test_coverage_calculated(self):
        r = ScreeningResult(total_fields=10, answered_fields=7)
        assert r.coverage == 0.7

    def test_to_dict(self):
        r = ScreeningResult(
            answers={"email": "test@test.com"},
            flags=["Needs human: Why this company?"],
            total_fields=5,
            answered_fields=4,
            human_required=1,
        )
        d = r.to_dict()
        assert d["total_fields"] == 5
        assert d["coverage"] == 0.8


class TestScreeningPipeline:
    def _make_pipeline(self):
        data = {
            "profile": {
                "first_name": "John",
                "last_name": "Doe",
                "full_name": "John Doe",
                "email": "john@example.com",
                "phone": "+1234567890",
                "location": "New York",
                "years_experience": "5",
                "current_title": "ML Engineer",
            },
            "skills": [
                {"category": "Languages", "items": "Python, TypeScript"},
                {"category": "ML", "items": "PyTorch, TensorFlow"},
            ],
            "preferences": {"requires_sponsorship": True, "remote_only": False},
        }
        return ScreeningPipeline(data)

    def test_answer_personal_fields(self):
        p = self._make_pipeline()
        fields = [
            {"name": "first_name", "label": "First Name", "type": "text"},
            {"name": "email", "label": "Email", "type": "email"},
            {"name": "phone", "label": "Phone", "type": "tel"},
        ]
        result = p.answer_all(fields)
        assert result.answers["first_name"] == "John"
        assert result.answers["email"] == "john@example.com"
        assert result.answers["phone"] == "+1234567890"

    def test_answer_yes_no_sponsorship(self):
        p = self._make_pipeline()
        fields = [
            {"name": "visa", "label": "Do you require visa sponsorship?", "type": "yes_no"},
        ]
        result = p.answer_all(fields)
        assert result.answers["visa"] == "Yes"

    def test_answer_yes_no_relocation(self):
        p = self._make_pipeline()
        fields = [
            {"name": "relocate", "label": "Are you willing to relocate?", "type": "yes_no"},
        ]
        result = p.answer_all(fields)
        assert result.answers["relocate"] == "Yes"

    def test_answer_experience_fields(self):
        p = self._make_pipeline()
        fields = [
            {"name": "years", "label": "Years of experience", "type": "number"},
        ]
        result = p.answer_all(fields)
        assert result.answers["years"] == "5"

    def test_answer_skills_fields(self):
        p = self._make_pipeline()
        fields = [
            {"name": "skills", "label": "Technical Skills", "type": "text"},
        ]
        result = p.answer_all(fields)
        assert "Python" in result.answers["skills"]

    def test_unknown_fields_flagged_for_human(self):
        p = self._make_pipeline()
        fields = [
            {"name": "custom_q", "label": "Why do you want to work here?", "type": "text"},
        ]
        result = p.answer_all(fields)
        assert result.human_required == 1
        assert len(result.flags) == 1
        assert "Needs human" in result.flags[0]

    def test_coverage_calculation(self):
        p = self._make_pipeline()
        fields = [
            {"name": "first_name", "label": "First Name", "type": "text"},
            {"name": "email", "label": "Email", "type": "email"},
            {"name": "why", "label": "Why this company?", "type": "text"},
        ]
        result = p.answer_all(fields)
        assert result.total_fields == 3
        assert result.answered_fields == 2
        assert result.coverage > 0.6

    def test_empty_fields(self):
        p = self._make_pipeline()
        result = p.answer_all([])
        assert result.total_fields == 0
        assert result.coverage == 0.0

    def test_remote_only_preference(self):
        data = {
            "profile": {"email": "a@b.com", "years_experience": "3"},
            "skills": [],
            "preferences": {"requires_sponsorship": False, "remote_only": True},
        }
        p = ScreeningPipeline(data)
        fields = [
            {"name": "remote", "label": "Are you open to remote work?", "type": "yes_no"},
        ]
        result = p.answer_all(fields)
        assert result.answers["remote"] == "Yes"
