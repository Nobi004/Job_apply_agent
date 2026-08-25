"""Tests for search module."""
import pytest
from unittest.mock import patch, MagicMock


class TestJobScorer:
    """Tests for job scoring."""

    def test_score_exact_title_match(self, sample_user_data):
        from src.matching.scorer import JobScorer

        scorer = JobScorer(sample_user_data.get("professional", {}))
        job = {
            "title": "AI Engineer",
            "description": "Python and machine learning",
            "remote": True,
        }
        score = scorer.score(job)
        assert score >= 50

    def test_score_no_match(self, sample_user_data):
        from src.matching.scorer import JobScorer

        scorer = JobScorer(sample_user_data.get("professional", {}))
        job = {
            "title": "Marketing Manager",
            "description": "Social media and content",
            "remote": False,
        }
        score = scorer.score(job)
        assert score < 50

    def test_score_remote_bonus(self, sample_user_data):
        from src.matching.scorer import JobScorer

        scorer = JobScorer(sample_user_data.get("professional", {}))
        job_remote = {"title": "AI Engineer", "description": "", "remote": True}
        job_office = {"title": "AI Engineer", "description": "", "remote": False}
        score_remote = scorer.score(job_remote)
        score_office = scorer.score(job_office)
        assert score_remote > score_office


class TestDeduplicator:
    """Tests for job deduplication."""

    def test_deduplicate_removes_duplicates(self):
        from src.matching.deduplicator import deduplicate

        jobs = [
            {"title": "AI Engineer", "company": "A", "url": "https://a.com/1"},
            {"title": "AI Engineer", "company": "A", "url": "https://a.com/1"},
            {"title": "ML Engineer", "company": "B", "url": "https://b.com/1"},
        ]
        result = deduplicate(jobs)
        assert len(result) == 2
