"""Pytest configuration and fixtures."""
import pytest
import sys
from pathlib import Path
from unittest.mock import MagicMock

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


@pytest.fixture
def sample_job():
    """Sample job data for testing."""
    return {
        "id": 1,
        "title": "AI Engineer",
        "company": "Test Company",
        "location": "Remote",
        "url": "https://example.com/job/1",
        "description": "We are looking for an AI Engineer with Python and LLM experience.",
        "source": "RemotiveScraper",
        "remote": True,
        "tags": ["python", "ai", "llm"],
        "match_score": 75.0,
        "applied": False,
    }


@pytest.fixture
def sample_user_data():
    """Sample user data for testing."""
    return {
        "personal_info": {
            "first_name": "MD Mahmudun",
            "last_name": "Nobi",
            "full_name": "MD. MAHMUDUN NOBI",
            "email": "mdmnb435@gmail.com",
            "phone": "+8801913619685",
            "location": "Dhaka, Bangladesh",
            "city": "Dhaka",
            "state": "Dhaka",
            "country": "Bangladesh",
            "linkedin": "https://linkedin.com/in/nobi004",
            "github": "https://github.com/Nobi004",
        },
        "professional": {
            "current_title": "AI Engineer",
            "target_role": "Gen AI Engineer",
            "skills": ["Python", "LangChain", "LangGraph", "RAG", "Agentic AI"],
        },
    }


@pytest.fixture
def sample_config():
    """Sample config for testing."""
    return {
        "user": {
            "name": "MD. MAHMUDUN NOBI",
            "email": "mdmnb435@gmail.com",
            "phone": "+8801913619685",
            "location": "Dhaka, Bangladesh",
            "title": "AI Engineer",
        },
        "search": {
            "keywords": ["AI Engineer", "ML Engineer"],
            "min_match_score": 50,
        },
        "apply": {
            "auto_apply": True,
            "max_applications_per_day": 20,
        },
        "alerts": {
            "telegram": {
                "enabled": True,
                "bot_token": "test-token",
                "chat_id": "123456",
            }
        },
    }
