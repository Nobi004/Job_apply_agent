"""Shared test fixtures for authenticated API tests."""

import os
from datetime import datetime, timezone

import pytest

# Set JWT_SECRET_KEY before any auth imports
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
# Disable global rate limiting: all tests share one app/limiter instance
os.environ.setdefault("TESTING", "true")
# Mark the environment so breach checks and other prod-only paths stay hermetic
os.environ.setdefault("ENVIRONMENT", "test")

from fastapi.testclient import TestClient

from src.api.deps import get_current_candidate_id, get_current_user, get_current_user_id, get_db
from src.api.main import app
from src.auth import create_access_token, hash_password
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.candidate import CandidateProfile
from src.models.user import Subscription, User


@pytest.fixture
def client():
    """Create test client with fresh DB and auth override."""
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    # Create a test user
    db = create_session()
    user = User(
        email="test@example.com",
        username="testuser",
        hashed_password=hash_password("testpass123"),
        full_name="Test User",
        is_active=True,
        is_admin=False,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    sub = Subscription(user_id=user.id, plan="free", max_applications_per_month=100)
    db.add(sub)

    profile = CandidateProfile(user_id=user.id, name="Test User", email="test@example.com")
    db.add(profile)
    db.commit()
    user_id = user.id
    profile_id = profile.id
    db.close()

    # Create admin user
    db = create_session()
    admin = User(
        email="admin@example.com",
        username="admin",
        hashed_password=hash_password("adminpass123"),
        full_name="Admin User",
        is_active=True,
        is_admin=True,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(admin)
    db.flush()
    admin_profile = CandidateProfile(user_id=admin.id, name="Admin User", email="admin@example.com")
    db.add(admin_profile)
    db.commit()
    admin_id = admin.id
    db.close()

    # Generate tokens
    user_token = create_access_token({"sub": str(user_id), "email": "test@example.com"})
    admin_token = create_access_token({"sub": str(admin_id), "email": "admin@example.com"})

    # Override get_current_user to return test user
    def override_get_current_user():
        db = create_session()
        u = db.query(User).filter(User.id == user_id).first()
        db.close()
        return u

    def override_get_current_user_id():
        return user_id

    def override_get_current_candidate_id():
        return profile_id

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_current_user_id] = override_get_current_user_id
    app.dependency_overrides[get_current_candidate_id] = override_get_current_candidate_id
    app.dependency_overrides[get_db] = get_db

    with TestClient(app) as c:
        c.user_token = user_token
        c.admin_token = admin_token
        c.user_id = user_id
        c.admin_id = admin_id
        c.profile_id = profile_id
        yield c

    app.dependency_overrides.clear()


@pytest.fixture
def unauth_client():
    """Create test client without auth override (for testing auth failures)."""
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    app.dependency_overrides[get_db] = get_db

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


def auth_header(token: str) -> dict:
    """Create authorization header dict."""
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_job():
    """Minimal job dict for apply module tests."""
    return {
        "title": "AI Engineer",
        "company": "TestCorp",
        "url": "https://example.com/jobs/ai-engineer",
        "description": "Python and machine learning",
        "location": "Remote",
        "remote": True,
    }


@pytest.fixture
def sample_user_data():
    """Minimal user data dict for matching/scoring tests."""
    return {
        "professional": {
            "skills": ["python", "machine learning", "data science", "sql"],
            "titles": ["AI Engineer", "ML Engineer", "Data Scientist"],
            "experience_years": 5,
            "location": "New York",
            "remote_ok": True,
        },
        "personal_info": {
            "full_name": "Test User",
            "email": "test@example.com",
            "phone": "+1234567890",
        },
    }
