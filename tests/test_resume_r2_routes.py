"""DEP-007 integration — resume routes against R2 backend (in-memory fake)."""

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.auth import create_access_token, hash_password
from tests.conftest import auth_header


class FakeR2:
    def __init__(self):
        self.objs = {}

    def put(self, *, key, data, content_type):
        assert key.startswith("users/")
        self.objs[key] = bytes(data)
        return key

    def get(self, *, key):
        if key not in self.objs:
            raise FileNotFoundError(key)
        return self.objs[key]

    def delete(self, *, key):
        self.objs.pop(key, None)

    def exists(self, *, key):
        return key in self.objs

    def generate_download_url(self, *, key, expires_in=900):
        return f"https://r2.example/{key}"


@pytest.fixture()
def r2_stack(monkeypatch, tmp_path):
    """One isolated stack: CWD + sqlite file + r2 settings + fake backend + user."""
    import src.api.routes.resumes as resumes_mod
    import src.db as db_mod
    import src.storage.factory as factory_mod
    from src.config import get_settings
    from src.db import create_session, get_engine
    from src.models.base import Base
    from src.models.candidate import CandidateProfile
    from src.models.user import User

    # Isolate from repo-root .env (pydantic dotenv source bypasses os.environ).
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/r2_routes.db")
    monkeypatch.setenv("STORAGE_BACKEND", "r2")
    monkeypatch.setenv("R2_ACCOUNT_ID", "t")
    monkeypatch.setenv("R2_ACCESS_KEY_ID", "t")
    monkeypatch.setenv("R2_SECRET_ACCESS_KEY", "t")
    monkeypatch.setenv("R2_BUCKET_NAME", "t")
    get_settings.cache_clear()
    assert resumes_mod.get_settings().storage_backend == "r2"

    # Rebind the engine + session-factory singletons to the tmp sqlite file.
    if db_mod._engine is not None:
        db_mod._engine.dispose()
        db_mod._engine = None
    db_mod._SessionFactory = None

    fake = FakeR2()
    monkeypatch.setattr(factory_mod, "get_storage_backend", lambda: fake)

    app.dependency_overrides.clear()
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = create_session()
    user = User(
        email="r2resume@example.com",
        username="r2resumeuser",
        hashed_password=hash_password("Test1234!xyz"),
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    db.add(CandidateProfile(user_id=user.id, name="R2 User", email="r2resume@example.com"))
    db.commit()
    token = create_access_token({"sub": str(user.id)})
    db.close()
    with TestClient(app) as client:
        client.auth_headers = auth_header(token)
        yield client, fake
    app.dependency_overrides.clear()
    get_settings.cache_clear()
    if db_mod._engine is not None:
        db_mod._engine.dispose()
        db_mod._engine = None
    db_mod._SessionFactory = None


def _storage_path(resume_id: int) -> str:
    from src.db import create_session
    from src.models.resume import Resume

    db = create_session()
    try:
        return db.query(Resume).filter(Resume.id == resume_id).first().storage_path
    finally:
        db.close()


def test_upload_stores_object_key_not_local_path(r2_stack):
    client, fake = r2_stack
    body = b"Jane Doe\njane@example.com\nSkills: Python, SQL"
    r = client.post(
        "/resumes",
        files={"file": ("r.txt", body, "text/plain")},
        data={"label": "R2", "role_tag": "backend"},
        headers=client.auth_headers,
    )
    assert r.status_code == 201, r.text
    key = _storage_path(r.json()["id"])
    assert key.startswith("users/")
    assert fake.objs[key] == body


def test_delete_removes_r2_object(r2_stack):
    client, fake = r2_stack
    body = b"Jane Doe\njane@example.com"
    r = client.post(
        "/resumes",
        files={"file": ("r.txt", body, "text/plain")},
        data={"label": "R2", "role_tag": "backend"},
        headers=client.auth_headers,
    )
    rid = r.json()["id"]
    key = _storage_path(rid)
    assert fake.exists(key=key)
    d = client.delete(f"/resumes/{rid}", headers=client.auth_headers)
    assert d.status_code == 204
    assert not fake.exists(key=key)
