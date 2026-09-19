"""F02: default credentials must never create staff, even on empty table."""
import os

from fastapi.testclient import TestClient

from src.api.main import app
from src.db import create_session, get_engine
from src.models.admin import AdminPrincipal
from src.models.base import Base


def _client():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


def test_production_bootstrap_defaults_create_nothing():
    _saved = os.environ.get("ENVIRONMENT")
    os.environ["ENVIRONMENT"] = "production"
    os.environ.pop("ADMIN_BOOTSTRAP_EMAIL", None)
    os.environ.pop("ADMIN_BOOTSTRAP_PASSWORD", None)
    try:
        from src.config import get_settings

        get_settings.cache_clear()
    except Exception:
        pass
    c = _client()
    try:
        r = c.post(
            "/api/admin/v1/auth/login",
            json={"email": "owner@example.com", "password": "OwnerPass1234!x"},
        )
        assert r.status_code == 401, r.text
        db = create_session()
        try:
            assert db.query(AdminPrincipal).count() == 0
        finally:
            db.close()
    finally:
        if _saved is None:
            os.environ.pop("ENVIRONMENT", None)
        else:
            os.environ["ENVIRONMENT"] = _saved
        try:
            from src.config import get_settings

            get_settings.cache_clear()
        except Exception:
            pass
