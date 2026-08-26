"""Tests for auth and billing routes."""
import pytest
from fastapi.testclient import TestClient
from src.db import get_engine, init_models
from src.models.base import Base
from src.api.main import app
from src.api.deps import get_db


@pytest.fixture
def client():
    """Create test client with fresh DB."""
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    app.dependency_overrides[get_db] = get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def auth_header(client):
    """Register a user and return auth header."""
    r = client.post("/auth/register", json={
        "email": "test@example.com",
        "username": "testuser",
        "password": "secret123",
        "full_name": "Test User",
    })
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestAuth:
    def test_register(self, client):
        r = client.post("/auth/register", json={
            "email": "new@example.com",
            "username": "newuser",
            "password": "pass123",
        })
        assert r.status_code == 201
        data = r.json()
        assert "access_token" in data
        assert data["user"]["email"] == "new@example.com"

    def test_duplicate_email(self, client):
        client.post("/auth/register", json={
            "email": "dup@example.com",
            "username": "user1",
            "password": "pass123",
        })
        r = client.post("/auth/register", json={
            "email": "dup@example.com",
            "username": "user2",
            "password": "pass123",
        })
        assert r.status_code == 409

    def test_login(self, client):
        client.post("/auth/register", json={
            "email": "login@example.com",
            "username": "loginuser",
            "password": "mypass",
        })
        r = client.post("/auth/login", json={
            "email": "login@example.com",
            "password": "mypass",
        })
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_login_wrong_password(self, client):
        client.post("/auth/register", json={
            "email": "wrong@example.com",
            "username": "wronguser",
            "password": "correct",
        })
        r = client.post("/auth/login", json={
            "email": "wrong@example.com",
            "password": "incorrect",
        })
        assert r.status_code == 401

    def test_get_me(self, client, auth_header):
        r = client.get("/auth/me", headers=auth_header)
        assert r.status_code == 200
        assert r.json()["email"] == "test@example.com"

    def test_get_me_no_token(self, client):
        r = client.get("/auth/me")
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
