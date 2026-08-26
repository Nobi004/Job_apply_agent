"""Tests for apply module."""
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock


class TestAutoApplyer:
    """Tests for auto-apply functionality."""

    def test_get_form_data(self, sample_job):
        from src.apply.auto_apply import AutoApplyer

        user_data = {
            "personal_info": {
                "full_name": "Test User",
                "email": "test@example.com",
                "phone": "+1234567890",
                "location": "Test City",
                "linkedin": "https://linkedin.com/in/test",
                "github": "https://github.com/test",
            }
        }
        with patch("src.apply.auto_apply.load_config", return_value={}):
            with patch("src.apply.auto_apply.load_user_data", return_value=user_data):
                applyer = AutoApplyer()
                form_data = applyer.get_form_data(sample_job)
                assert form_data["email"] == "test@example.com"
                assert form_data["phone"] == "+1234567890"
                assert form_data["job_url"] == sample_job["url"]
                assert form_data["full_name"] == "Test User"

    def test_get_copy_text(self, sample_job):
        from src.apply.auto_apply import AutoApplyer

        user_data = {
            "personal_info": {
                "full_name": "Test User",
                "email": "test@example.com",
                "phone": "+1234567890",
                "location": "Test City",
                "linkedin": "https://linkedin.com/in/test",
                "github": "https://github.com/test",
            }
        }
        with patch("src.apply.auto_apply.load_config", return_value={}):
            with patch("src.apply.auto_apply.load_user_data", return_value=user_data):
                applyer = AutoApplyer()
                copy_text = applyer.get_copy_text(sample_job)
                assert "test@example.com" in copy_text
                assert "Test User" in copy_text
                assert sample_job["title"] in copy_text


class TestCoverLetterGenerator:
    """Tests for cover letter generation."""

    def test_generate_cover_letter(self, sample_job):
        from src.apply.cover_letter import CoverLetterGenerator

        gen = CoverLetterGenerator()
        with patch("pathlib.Path.mkdir"):
            with patch("builtins.open", MagicMock()):
                result = gen.generate(sample_job)
                assert result.endswith(".txt")
