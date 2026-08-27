"""Shared test fixtures for authenticated API tests."""
import os
import pytest

# Set JWT_SECRET_KEY before any auth imports
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")

from fastapi.testclient import TestClient
from src.db import get_engine, init_models, create_session
from src.models.base import Base
from src.models.user import User, Subscription
from src.api.main import app
from src.api.deps import get_db, get_current_user
from src.auth import hash_password, create_access_token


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
    )
    db.add(user)
    db.flush()
    sub = Subscription(user_id=user.id, plan="free", max_applications_per_month=100)
    db.add(sub)
    db.commit()
    user_id = user.id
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
    )
    db.add(admin)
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

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_db] = get_db

    with TestClient(app) as c:
        c.user_token = user_token
        c.admin_token = admin_token
        c.user_id = user_id
        c.admin_id = admin_id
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
