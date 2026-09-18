"""Admin isolation tests: revocation + non-revealing 404s."""
from fastapi.testclient import TestClient

from src.api.main import app
from .helpers import provision_owner
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.user import User
from src.auth import hash_password


def _client_with_users():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    db.add(User(email="a@example.com", username="a1", hashed_password=hash_password("Password1234!x")))
    db.add(User(email="b@example.com", username="b1", hashed_password=hash_password("Password1234!x")))
    db.commit()
    db.close()
    return TestClient(app)


def _staff(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200
    return r.json()["access_token"]


def test_revoked_session_denied():
    c = _client_with_users()
    token = _staff(c)
    # Logout revokes; subsequent use denied (SEC-04).
    assert c.post("/api/admin/v1/auth/logout", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    r = c.get("/api/admin/v1/users", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_unknown_user_is_404_not_500():
    c = _client_with_users()
    token = _staff(c)
    r = c.get("/api/admin/v1/users/999999/overview", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 404
