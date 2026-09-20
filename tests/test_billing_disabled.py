"""Free-mode billing tests (TDD RED)."""
import os
from contextlib import contextmanager
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from src.api.deps import get_current_user
from src.api.main import app
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.user import Subscription, User


@contextmanager
def _env(**overrides):
    """Temporarily set env vars, restoring exact prior state afterward."""
    saved = {k: os.environ.get(k) for k in overrides}
    os.environ.update(overrides)
    try:
        from src.config import get_settings

        get_settings.cache_clear()
    except Exception:
        pass
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        try:
            from src.config import get_settings

            get_settings.cache_clear()
        except Exception:
            pass


def _make_client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    user = User(
        email="free@example.com",
        username="freeuser",
        hashed_password=hash_password("testpass1234"),
        is_active=True,
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    db.add(Subscription(user_id=user.id, plan="free", max_applications_per_month=20))
    db.commit()
    uid = user.id
    db.close()

    def _override():
        db2 = create_session()
        u = db2.query(User).filter(User.id == uid).first()
        db2.close()
        return u

    app.dependency_overrides[get_current_user] = _override
    return TestClient(app), uid


def test_free_mode_subscription_unlimited():
    with _env(BILLING_ENABLED="false"):
        c, _ = _make_client()
        try:
            r = c.get("/billing/subscription")
            assert r.status_code == 200
            data = r.json()
            assert data["plan"] == "free"
            assert data["max_applications_per_month"] == 9999
        finally:
            app.dependency_overrides.clear()


def test_production_forces_free_mode_even_when_flag_on():
    """Live safety: mock billing can never run in production (master plan 10.1)."""
    with _env(BILLING_ENABLED="true", ENVIRONMENT="production"):
        c, _ = _make_client()
        try:
            r = c.get("/billing/subscription")
            assert r.status_code == 200
            assert r.json()["max_applications_per_month"] == 9999
            assert c.post("/billing/subscribe?plan=pro").status_code == 410
        finally:
            app.dependency_overrides.clear()


def test_free_mode_subscribe_blocked():
    with _env(BILLING_ENABLED="false"):
        c, _ = _make_client()
        try:
            r = c.post("/billing/subscribe?plan=pro")
            assert r.status_code == 410
        finally:
            app.dependency_overrides.clear()
