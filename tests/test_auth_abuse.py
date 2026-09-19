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
    # Register already issued the verification OTP; exercise the attempt cap.
    for _ in range(5):
        assert client.post("/auth/verify", json={"code": "000000"}, headers=headers).status_code == 400
    assert client.post("/auth/verify", json={"code": "000000"}, headers=headers).status_code == 429


def test_resend_cooldown(client):
    _real_auth()
    token = _fresh_user(client, "cool@example.com", "cooluser")
    headers = _auth_header(token)
    # Register issues an OTP, so an immediate resend hits the cooldown.
    r = client.post("/auth/resend", headers=headers)
    assert r.status_code == 429
    assert "Retry-After" in r.headers


def test_forgot_unknown_email_identical(client):
    _real_auth()
    _fresh_user(client, "known@example.com", "knownuser")
    r1 = client.post("/auth/forgot", json={"email": "nobody@example.com"})
    r2 = client.post("/auth/forgot", json={"email": "known@example.com"})
    assert r1.status_code == r2.status_code == 200
    assert r1.json() == r2.json()


def _cookie(rt=None, at=None):
    parts = []
    if rt:
        parts.append(f"careeros_rt={rt}")
    if at:
        parts.append(f"careeros_at={at}")
    return {"Cookie": "; ".join(parts)}


def test_refresh_reuse_kills_family_and_alerts(client):
    from unittest.mock import patch

    _real_auth()
    assert (
        client.post(
            "/auth/login", json={"email": "test@example.com", "password": "testpass123"}
        ).status_code
        == 200
    )
    old_rt = client.cookies["careeros_rt"]
    r = client.post("/auth/refresh", headers=_cookie(rt=old_rt))
    assert r.status_code == 200
    new_rt = r.json()["refresh_token"]
    with patch("src.api.routes.auth._send_auth_email") as mail:
        r2 = client.post("/auth/refresh", json={"refresh_token": old_rt})
        assert r2.status_code == 401
        assert mail.called
        assert "test@example.com" in mail.call_args[0][0]
    assert client.post("/auth/refresh", json={"refresh_token": new_rt}).status_code == 401


def test_breached_password_check_fail_open(monkeypatch):
    from unittest.mock import patch

    from src.api.routes.auth import _is_password_breached

    # The helper is disabled under ENVIRONMENT=test (set by conftest);
    # lift it here so the mocked-provider paths execute.
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    with patch("src.api.routes.auth.requests.get", side_effect=Exception("no network")):
        assert _is_password_breached("anything-really-long-enough") is False
    fake_resp = type("R", (), {"status_code": 200, "text": "51CC54B60534F68D0F614FCC67950151353:3\nFFFFF:1"})
    with patch("src.api.routes.auth.requests.get", return_value=fake_resp):
        assert _is_password_breached("passwordpassword") is True
    with patch("src.api.routes.auth.requests.get", return_value=fake_resp):
        assert _is_password_breached("Xq9#mZvL2kPqW7!") is False
