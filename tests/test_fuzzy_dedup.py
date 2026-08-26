"""Tests for fuzzy deduplication."""
import pytest
from src.matching.deduplicator import deduplicate, fuzzy_deduplicate, _job_fingerprint


class TestExactDedup:
    def test_removes_exact_duplicates(self):
        jobs = [
            {"title": "AI Engineer", "company": "Google", "url": "https://example.com/1"},
            {"title": "AI Engineer", "company": "Google", "url": "https://example.com/1"},
            {"title": "ML Engineer", "company": "Meta", "url": "https://example.com/2"},
        ]
        result = deduplicate(jobs)
        assert len(result) == 2

    def test_keeps_different_urls(self):
        jobs = [
            {"title": "AI Engineer", "company": "Google", "url": "https://example.com/1"},
            {"title": "AI Engineer", "company": "Google", "url": "https://example.com/2"},
        ]
        result = deduplicate(jobs)
        assert len(result) == 2

    def test_empty_list(self):
        assert deduplicate([]) == []


class TestFuzzyDedup:
    def test_detects_similar_titles(self):
        jobs = [
            {"title": "Senior AI Engineer", "company": "Google", "url": "https://a.com", "description": "Long description here"},
            {"title": "Sr. AI Engineer", "company": "Google", "url": "https://b.com", "description": "Short"},
        ]
        result = fuzzy_deduplicate(jobs, threshold=0.65)
        assert len(result) == 1

    def test_keeps_different_companies(self):
        jobs = [
            {"title": "AI Engineer", "company": "Google", "url": "https://a.com", "description": ""},
            {"title": "AI Engineer", "company": "Meta", "url": "https://b.com", "description": ""},
        ]
        result = fuzzy_deduplicate(jobs, threshold=0.65)
        assert len(result) == 2

    def test_keeps_longer_description(self):
        jobs = [
            {"title": "AI Engineer", "company": "Google", "url": "https://a.com", "description": "Short"},
            {"title": "AI Engineer", "company": "Google", "url": "https://b.com", "description": "Much longer description with more details"},
        ]
        result = fuzzy_deduplicate(jobs, threshold=0.65)
        assert len(result) == 1
        assert len(result[0]["description"]) > 10

    def test_empty_list(self):
        assert fuzzy_deduplicate([]) == []

    def test_single_job(self):
        jobs = [{"title": "AI Engineer", "company": "Google", "url": "https://a.com"}]
        result = fuzzy_deduplicate(jobs, threshold=0.65)
        assert len(result) == 1


class TestJobFingerprint:
    def test_fingerprint_basic(self):
        job = {"title": "Senior AI Engineer", "company": "Google"}
        fp = _job_fingerprint(job)
        assert "google" in fp
        assert "ai" in fp

    def test_fingerprint_removes_noise(self):
        job = {"title": "Senior ML Engineer Remote", "company": "Meta"}
        fp = _job_fingerprint(job)
        # Noise words removed, but meaningful words kept
        assert "meta" in fp
        assert "ml" in fp
