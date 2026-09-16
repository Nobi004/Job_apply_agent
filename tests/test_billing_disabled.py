"""Free-mode billing tests (TDD RED)."""
import os

from fastapi.testclient import TestClient

from src.api.deps import get_current_user
from src.api.main import app
from src.auth import hash_password
from src.db import create_session, get_engine
from src.models.base import Base
from src.models.user import Subscription, User
from datetime import datetime, timezone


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
    os.environ["BILLING_ENABLED"] = "false"
    # Clear settings cache so new env is picked up
    try:
        from src.config import get_settings
        get_settings.cache_clear()
    except Exception:
        pass
    c, _ = _make_client()
    try:
        r = c.get("/billing/subscription")
        assert r.status_code == 200
        data = r.json()
        assert data["plan"] == "free"
        assert data["max_applications_per_month"] == 9999
    finally:
        app.dependency_overrides.clear()
        os.environ.pop("BILLING_ENABLED", None)
        try:
            from src.config import get_settings
            get_settings.cache_clear()
        except Exception:
            pass


def test_production_forces_free_mode_even_when_flag_on():
    """Live safety: mock billing can never run in production (master plan 10.1)."""
    os.environ["BILLING_ENABLED"] = "true"
    os.environ["ENVIRONMENT"] = "production"
    try:
        from src.config import get_settings
        get_settings.cache_clear()
    except Exception:
        pass
    c, _ = _make_client()
    try:
        r = c.get("/billing/subscription")
        assert r.status_code == 200
        assert r.json()["max_applications_per_month"] == 9999
        assert c.post("/billing/subscribe?plan=pro").status_code == 410
    finally:
        app.dependency_overrides.clear()
        os.environ.pop("BILLING_ENABLED", None)
        os.environ.pop("ENVIRONMENT", None)
        try:
            from src.config import get_settings
            get_settings.cache_clear()
        except Exception:
            pass
    os.environ["BILLING_ENABLED"] = "false"


def test_free_mode_subscribe_blocked():
    os.environ["BILLING_ENABLED"] = "false"
    try:
        from src.config import get_settings
        get_settings.cache_clear()
    except Exception:
        pass
    c, _ = _make_client()
    try:
        r = c.post("/billing/subscribe?plan=pro")
        assert r.status_code == 410
    finally:
        app.dependency_overrides.clear()
        os.environ.pop("BILLING_ENABLED", None)
        try:
            from src.config import get_settings
            get_settings.cache_clear()
        except Exception:
            pass
