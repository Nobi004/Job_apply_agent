"""Tests for apply module."""
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock


class TestAutoApplyer:
    """Tests for auto-apply functionality."""

    def test_get_form_data(self, sample_job, sample_config):
        from src.apply.auto_apply import AutoApplyer

        with patch("src.apply.auto_apply.load_config", return_value=sample_config):
            with patch("src.apply.auto_apply.load_user_data", return_value={"personal_info": sample_config["user"]}):
                applyer = AutoApplyer()
                form_data = applyer.get_form_data(sample_job)
                assert "email" in form_data
                assert "phone" in form_data
                assert form_data["job_url"] == sample_job["url"]

    def test_get_copy_text(self, sample_job, sample_config):
        from src.apply.auto_apply import AutoApplyer

        with patch("src.apply.auto_apply.load_config", return_value=sample_config):
            with patch("src.apply.auto_apply.load_user_data", return_value={"personal_info": sample_config["user"]}):
                applyer = AutoApplyer()
                copy_text = applyer.get_copy_text(sample_job)
                assert "mdmnb435@gmail.com" in copy_text


class TestCoverLetterGenerator:
    """Tests for cover letter generation."""

    def test_generate_cover_letter(self, sample_job):
        from src.apply.cover_letter import CoverLetterGenerator

        gen = CoverLetterGenerator()
        with patch.object(gen.OUTPUT_DIR, "mkdir"):
            with patch("builtins.open", MagicMock()):
                result = gen.generate(sample_job)
                assert result.endswith(".txt")
