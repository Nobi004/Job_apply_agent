"""Tests for auth and billing routes."""

import os
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from src.api.deps import get_current_user, get_db
from src.api.main import app
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.user import Subscription, User


@pytest.fixture(autouse=True)
def _billing_enabled():
    """Legacy billing tests exercise the mock-Stripe flow — force flag on."""
    saved = os.environ.get("BILLING_ENABLED")
    os.environ["BILLING_ENABLED"] = "true"
    try:
        from src.config import get_settings

        get_settings.cache_clear()
    except Exception:
        pass
    yield
    if saved is None:
        os.environ.pop("BILLING_ENABLED", None)
    else:
        os.environ["BILLING_ENABLED"] = saved
    try:
        from src.config import get_settings

        get_settings.cache_clear()
    except Exception:
        pass


@pytest.fixture
def client():
    """Create test client with fresh DB and auth override."""
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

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
    sub = Subscription(user_id=user.id, plan="free", max_applications_per_month=20)
    db.add(sub)
    db.commit()
    user_id = user.id
    db.close()

    def override_get_current_user():
        db = create_session()
        u = db.query(User).filter(User.id == user_id).first()
        db.close()
        return u

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_db] = get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def auth_header(client):
    """Register a user and return auth header."""
    r = client.post(
        "/auth/register",
        json={
            "email": "authtest@example.com",
            "username": "authtestuser",
            "password": "secret123456",
            "full_name": "Auth Test User",
        },
    )
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestAuth:
    def test_register(self, client):
        r = client.post(
            "/auth/register",
            json={
                "email": "new@example.com",
                "username": "newuser",
                "password": "password1234",
            },
        )
        assert r.status_code == 201
        data = r.json()
        assert "access_token" in data
        assert data["user"]["email"] == "new@example.com"

    def test_duplicate_email(self, client):
        client.post(
            "/auth/register",
            json={
                "email": "dup@example.com",
                "username": "user1",
                "password": "password1234",
            },
        )
        r = client.post(
            "/auth/register",
            json={
                "email": "dup@example.com",
                "username": "user2",
                "password": "password1234",
            },
        )
        assert r.status_code == 409

    def test_login(self, client):
        client.post(
            "/auth/register",
            json={
                "email": "login@example.com",
                "username": "loginuser",
                "password": "mypass123456",
            },
        )
        db = create_session()
        db.query(User).filter_by(email="login@example.com").update(
            {"email_verified_at": datetime.now(timezone.utc)}
        )
        db.commit()
        db.close()
        r = client.post(
            "/auth/login",
            json={
                "email": "login@example.com",
                "password": "mypass123456",
            },
        )
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_login_wrong_password(self, client):
        client.post(
            "/auth/register",
            json={
                "email": "wrong@example.com",
                "username": "wronguser",
                "password": "correct123456",
            },
        )
        r = client.post(
            "/auth/login",
            json={
                "email": "wrong@example.com",
                "password": "incorrect-pass",
            },
        )
        assert r.status_code == 401

    def test_get_me(self, client, auth_header):
        r = client.get("/auth/me", headers=auth_header)
        assert r.status_code == 200
        assert r.json()["email"] == "test@example.com"

    def test_get_me_no_token(self, client):
        saved = app.dependency_overrides.pop(get_current_user, None)
        r = client.get("/auth/me")
        if saved:
            app.dependency_overrides[get_current_user] = saved
        assert r.status_code == 401


class TestBilling:
    def test_get_free_subscription(self, client, auth_header):
        r = client.get("/billing/subscription", headers=auth_header)
        assert r.status_code == 200
        assert r.json()["plan"] == "free"
        assert r.json()["max_applications_per_month"] == 20

    def test_subscribe_pro(self, client, auth_header):
        r = client.post("/billing/subscribe?plan=pro", headers=auth_header)
        assert r.status_code == 200
        data = r.json()
        assert data["plan"] == "pro"
        assert data["price_monthly"] == 29
        assert data["max_applications_per_month"] == 200

    def test_subscribe_invalid_plan(self, client, auth_header):
        r = client.post("/billing/subscribe?plan=invalid", headers=auth_header)
        assert r.status_code == 400

    def test_cancel_subscription(self, client, auth_header):
        client.post("/billing/subscribe?plan=pro", headers=auth_header)
        r = client.post("/billing/cancel", headers=auth_header)
        assert r.status_code == 200
        assert r.json()["status"] == "canceled"

    def test_downgrade_plan(self, client, auth_header):
        client.post("/billing/subscribe?plan=pro", headers=auth_header)
        r = client.post("/billing/subscribe?plan=free", headers=auth_header)
        assert r.status_code == 200
        assert r.json()["plan"] == "free"
