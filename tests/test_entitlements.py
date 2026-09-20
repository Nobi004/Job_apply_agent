"""Repair 3 RED: one evaluator drives customer guard and admin inspector."""

from src.auth import hash_password
from src.db import create_session, get_engine
from src.entitlements import evaluate
from src.models.base import Base
from src.models.user import User


def _db():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return create_session()


def test_unverified_user_denied_with_reason():
    db = _db()
    try:
        u = User(email="n@example.com", username="novfy", hashed_password=hash_password("Password1234!x"))
        db.add(u)
        db.commit()
        result = evaluate(db, u.id, "resume.generated")
        assert result["enabled"] is False
        assert "EMAIL_UNVERIFIED" in result["reasons"]
    finally:
        db.close()


def test_quota_exhaustion_disables_with_reason():
    import os

    _saved_billing = os.environ.get("BILLING_ENABLED")
    os.environ["BILLING_ENABLED"] = "true"
    try:
        from src.config import get_settings

        get_settings.cache_clear()
        db = _db()
        try:
            from datetime import datetime, timezone

            u = User(
                email="q@example.com",
                username="quotauser",
                hashed_password=hash_password("Password1234!x"),
                email_verified_at=datetime.now(timezone.utc),
            )
            db.add(u)
            db.commit()
            from src.admin.usage import reserve

            for i in range(20):
                reserve(db, user_id=u.id, meter="resume.generated", operation_key=f"fill-{i}")
            result = evaluate(db, u.id, "resume.generated")
            assert result["enabled"] is False
            assert "QUOTA_EXHAUSTED" in result["reasons"]
            assert result["remaining"] == 0
        finally:
            db.close()
    finally:
        if _saved_billing is None:
            os.environ.pop("BILLING_ENABLED", None)
        else:
            os.environ["BILLING_ENABLED"] = _saved_billing
        try:
            from src.config import get_settings

            get_settings.cache_clear()
        except Exception:
            pass


def test_admin_inspector_matches_evaluator():
    from fastapi.testclient import TestClient

    from src.api.main import app
    from tests.admin.helpers import provision_owner

    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    try:
        u = User(email="agree@example.com", username="agreeuser", hashed_password=hash_password("Password1234!x"))
        db.add(u)
        db.commit()
        uid = u.id
        direct = evaluate(db, uid, "resume.generated")
    finally:
        db.close()
    c = TestClient(app)
    provision_owner()
    token = c.post(
        "/api/admin/v1/auth/login", json={"email": "owner@example.com", "password": "OwnerPass1234!x"}
    ).json()["access_token"]
    shown = c.get(f"/api/admin/v1/users/{uid}/effective-access", headers={"Authorization": f"Bearer {token}"}).json()
    assert shown["features"][0]["enabled"] == direct["enabled"]
    assert shown["features"][0]["reasons"] == direct["reasons"]


def test_last_credit_single_winner():
    from src.admin.usage import QuotaExceeded, reserve

    db = _db()
    try:
        u = User(email="race@example.com", username="raceuser", hashed_password=hash_password("Password1234!x"))
        db.add(u)
        db.commit()
        _, first = reserve(db, user_id=u.id, meter="search.completed", operation_key="race-1", allowance=1)
        assert first is True
        try:
            reserve(db, user_id=u.id, meter="search.completed", operation_key="race-2", allowance=1)
            raise AssertionError("second reservation must fail")
        except QuotaExceeded:
            pass
        # Same key retried: no double debit, returns existing.
        _, again = reserve(db, user_id=u.id, meter="search.completed", operation_key="race-1", allowance=1)
        assert again is False
    finally:
        db.close()


def test_rollout_flag_disables_feature():
    import json

    from src.models.admin_analytics import FlagVersion

    db = _db()
    try:
        from datetime import datetime, timezone

        u = User(
            email="flag@example.com",
            username="flaguser",
            hashed_password=hash_password("Password1234!x"),
            email_verified_at=datetime.now(timezone.utc),
        )
        db.add(u)
        db.commit()
        assert evaluate(db, u.id, "resume.generated")["enabled"] is True
        db.add(FlagVersion(flag="rollout.resume.generated", version=1, value_json=json.dumps({"enabled": False})))
        db.commit()
        result = evaluate(db, u.id, "resume.generated")
        assert result["enabled"] is False
        assert "ROLLOUT_EXCLUDED" in result["reasons"]
    finally:
        db.close()
