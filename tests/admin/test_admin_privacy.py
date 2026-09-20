"""Privacy deletion RED: full ownership graph, no orphan candidate."""
from fastapi.testclient import TestClient

from src.api.main import app
from .helpers import provision_owner
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.candidate import CandidateProfile
from src.models.user import User


def _client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    u = User(email="del@example.com", username="deluser", hashed_password=hash_password("Password1234!x"))
    db.add(u)
    db.flush()
    db.add(CandidateProfile(user_id=u.id, name="Del", email="del@example.com"))
    db.commit()
    uid = u.id
    db.close()
    return TestClient(app), uid


def _staff(c):
    provision_owner()
    r = c.post("/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"})
    assert r.status_code == 200
    t = r.json()["access_token"]
    s = c.post(
        "/api/admin/v1/auth/step-up",
        json={"password": "OwnerPass1234!x"},
        headers={"Authorization": f"Bearer {t}"},
    )
    assert s.status_code == 200, s.text
    return t


def test_privacy_deletion_traverses_graph():
    c, uid = _client()
    t = _staff(c)
    r = c.post("/api/admin/v1/data-requests", json={"user_id": uid, "type": "deletion"}, headers={"Authorization": f"Bearer {t}"})
    assert r.status_code in (200, 202), r.text
    db = create_session()
    try:
        assert db.query(User).filter(User.id == uid).first() is None
        assert db.query(CandidateProfile).filter(CandidateProfile.user_id == uid).first() is None
        from src.models.admin_cases import DeletionTombstone

        assert db.query(DeletionTombstone).filter(DeletionTombstone.user_id == uid).first() is not None
    finally:
        db.close()
