"""Abuse-resistance tests â€” lockout, OTP brute-force caps, resend cooldown."""

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")

from datetime import datetime, timedelta, timezone


def _real_auth():
    from src.api.main import app

    app.dependency_overrides.clear()


def _fresh_user(client, email, username):
    r = client.post(
        "/auth/register",
        json={"email": email, "username": username, "password": "Test1234!xyz"},
    )
    assert r.status_code == 201
    return r.json()["access_token"]


def _auth_header(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_lockout_flow(client):
    from src.api.routes.auth import init_login_limiter
    from src.db import create_session
    from src.models.user import User

    _real_auth()
    init_login_limiter()
    bad = {"email": "test@example.com", "password": "wrongpass123"}
    for _ in range(5):
        assert client.post("/auth/login", json=bad).status_code == 401
    r = client.post("/auth/login", json=bad)
    assert r.status_code == 423
    assert "Retry-After" in r.headers
    r2 = client.post("/auth/login", json={"email": "test@example.com", "password": "testpass123"})
    assert r2.status_code == 423

    db = create_session()
    user = db.query(User).filter_by(email="test@example.com").first()
    user.locked_until = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    db.close()
    init_login_limiter()
    assert client.post("/auth/login", json={"email": "test@example.com", "password": "testpass123"}).status_code == 200


def test_otp_brute_force_capped(client):
    _real_auth()
    token = _fresh_user(client, "brute@example.com", "bruteuser")
    headers = _auth_header(token)
    assert client.post("/auth/resend", headers=headers).status_code == 200
    for _ in range(5):
        assert client.post("/auth/verify", json={"code": "000000"}, headers=headers).status_code == 400
    assert client.post("/auth/verify", json={"code": "000000"}, headers=headers).status_code == 429


def test_resend_cooldown(client):
    _real_auth()
    token = _fresh_user(client, "cool@example.com", "cooluser")
    headers = _auth_header(token)
    assert client.post("/auth/resend", headers=headers).status_code == 200
    r = client.post("/auth/resend", headers=headers)
    assert r.status_code == 429
    assert "Retry-After" in r.headers
