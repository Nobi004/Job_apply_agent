"""Tests for tracker module."""
import pytest
import tempfile
import sqlite3
from pathlib import Path
from unittest.mock import patch


class TestDatabase:
    """Tests for database operations."""

    def test_save_job(self):
        from src.tracker.database import save_job, DB_PATH

        job = {
            "title": "Test Job",
            "company": "Test Co",
            "location": "Remote",
            "url": "https://test.com/job/1",
            "source": "test",
            "description": "Test description",
            "salary": "",
            "remote": True,
            "tags": "python,ai",
            "match_score": 75.0,
        }
        job_id = save_job(job)
        assert job_id is not None

    def test_get_all_jobs(self):
        from src.tracker.database import get_all_jobs

        jobs = get_all_jobs()
        assert isinstance(jobs, list)
