"""DEP-007 — StorageBackend: local CRUD, key safety, factory, R2 (mocked)."""

import pytest

from src.storage.base import build_object_key
from src.storage.factory import get_storage_backend
from src.storage.local import LocalStorageBackend


@pytest.fixture()
def local(tmp_path):
    return LocalStorageBackend(tmp_path / "store")


class TestKeyBuilder:
    def test_resume_key(self):
        k = build_object_key("resumes", 7, "abc123")
        assert k == "users/7/resumes/abc123"

    def test_application_keys(self):
        assert build_object_key("documents", 7, "tok", 42) == ("users/7/applications/42/resume/tok")
        assert build_object_key("cover-letters", 7, "tok", 42) == ("users/7/applications/42/cover-letter/tok")

    def test_rejects_bad_user(self):
        with pytest.raises(ValueError):
            build_object_key("resumes", 0, "x")

    def test_rejects_bad_combo(self):
        with pytest.raises(ValueError):
            build_object_key("cover-letters", 1, "x")  # needs application_id


class TestLocalBackend:
    def test_roundtrip(self, local):
        key = build_object_key("resumes", 1, "r1")
        local.put(key=key, data=b"hello", content_type="application/pdf")
        assert local.exists(key=key)
        assert local.get(key=key) == b"hello"

    def test_overwrite_idempotent(self, local):
        key = build_object_key("resumes", 1, "r1")
        local.put(key=key, data=b"v1", content_type="text/plain")
        local.put(key=key, data=b"v2", content_type="text/plain")
        assert local.get(key=key) == b"v2"

    def test_missing_get_raises(self, local):
        with pytest.raises(FileNotFoundError):
            local.get(key="users/1/resumes/nope")

    def test_delete_idempotent(self, local):
        key = build_object_key("resumes", 1, "r1")
        local.delete(key=key)  # missing → no-op
        local.put(key=key, data=b"x", content_type="text/plain")
        local.delete(key=key)
        assert not local.exists(key=key)
        local.delete(key=key)

    @pytest.mark.parametrize("bad", ["../evil", "/abs/path", "users/1/../../etc", "", "a" * 600, "bad key!"])
    def test_rejects_unsafe_keys(self, local, bad):
        with pytest.raises(ValueError):
            local.put(key=bad, data=b"x", content_type="text/plain")


class FakeS3:
    """Minimal in-memory S3 stand-in for R2StorageBackend tests."""

    def __init__(self):
        self.objs = {}

    def put_object(self, *, Bucket, Key, Body, ContentType):
        self.objs[Key] = (bytes(Body), ContentType)

    def get_object(self, *, Bucket, Key):
        if Key not in self.objs:
            raise type("NoSuchKey", (Exception,), {})("missing")
        data, _ = self.objs[Key]

        class Body:
            def read(self):
                return data

        return {"Body": Body()}

    def delete_object(self, *, Bucket, Key):
        self.objs.pop(Key, None)

    def head_object(self, *, Bucket, Key):
        if Key not in self.objs:
            raise Exception("NotFound")

    def generate_presigned_url(self, op, Params, ExpiresIn):
        assert op == "get_object"
        return f"https://r2.example/{Params['Bucket']}/{Params['Key']}?exp={ExpiresIn}"


def _r2(**over):
    from src.storage.r2 import R2StorageBackend

    kw = dict(
        account_id="acct",
        access_key_id="key",
        secret_access_key="secret",
        bucket="bkt",
        client=FakeS3(),
    )
    kw.update(over)
    return R2StorageBackend(**kw)


class TestR2Backend:
    def test_roundtrip_and_signed_url(self):
        r2 = _r2()
        key = build_object_key("resumes", 3, "doc1")
        r2.put(key=key, data=b"pdf-bytes", content_type="application/pdf")
        assert r2.exists(key=key)
        assert r2.get(key=key) == b"pdf-bytes"
        url = r2.generate_download_url(key=key)
        assert url.startswith("https://r2.example/") and "doc1" in url
        assert "secret" not in url  # no credential leakage in URL

    def test_missing_get_raises(self):
        with pytest.raises(FileNotFoundError):
            _r2().get(key="users/9/resumes/ghost")

    def test_requires_creds(self):
        from src.storage.r2 import R2StorageBackend

        with pytest.raises(ValueError):
            R2StorageBackend(
                account_id="",
                access_key_id="",
                secret_access_key="",
                bucket="",
                client=FakeS3(),
            )


class TestFactory:
    def test_defaults_local(self, monkeypatch, tmp_path):
        monkeypatch.setenv("STORAGE_BACKEND", "local")
        monkeypatch.setenv("LOCAL_STORAGE_ROOT", str(tmp_path))
        assert isinstance(get_storage_backend(), LocalStorageBackend)

    def test_unknown_rejected(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "s3")
        with pytest.raises(ValueError, match="unknown STORAGE_BACKEND"):
            get_storage_backend()

    def test_r2_missing_creds_fails_fast(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "r2")
        for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME"):
            monkeypatch.delenv(k, raising=False)
        with pytest.raises(ValueError):
            get_storage_backend()


class TestProdConfigStorage:
    def test_prod_local_rejected(self, monkeypatch, tmp_path):
        import src.config as config_mod

        monkeypatch.chdir(tmp_path)
        base = {
            "ENVIRONMENT": "production",
            "DATABASE_URL": "postgresql://u:p@localhost:5432/db",
            "JWT_SECRET_KEY": "0123456789abcdef0123456789abcdef",
            "SECRET_KEY": "fedcba9876543210fedcba9876543210",
            "LLM_PROVIDER": "openrouter",
            "OPENROUTER_API_KEY": "dummy",
            "STORAGE_BACKEND": "local",
        }
        for k, v in base.items():
            monkeypatch.setenv(k, v)
        config_mod.get_settings.cache_clear()
        with pytest.raises(ValueError, match="STORAGE_BACKEND.*r2"):
            config_mod.Settings()
        config_mod.get_settings.cache_clear()

    def test_prod_r2_boots(self, monkeypatch, tmp_path):
        import src.config as config_mod

        monkeypatch.chdir(tmp_path)
        base = {
            "ENVIRONMENT": "production",
            "DATABASE_URL": "postgresql://u:p@localhost:5432/db",
            "JWT_SECRET_KEY": "0123456789abcdef0123456789abcdef",
            "SECRET_KEY": "fedcba9876543210fedcba9876543210",
            "LLM_PROVIDER": "openrouter",
            "OPENROUTER_API_KEY": "dummy",
            "STORAGE_BACKEND": "r2",
            "R2_ACCOUNT_ID": "a",
            "R2_ACCESS_KEY_ID": "k",
            "R2_SECRET_ACCESS_KEY": "s",
            "R2_BUCKET_NAME": "b",
        }
        for k, v in base.items():
            monkeypatch.setenv(k, v)
        config_mod.get_settings.cache_clear()
        s = config_mod.Settings()
        assert s.storage_backend == "r2"
        config_mod.get_settings.cache_clear()
