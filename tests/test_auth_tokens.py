"""Auth token tests — session tables migration first (TDD)."""
import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")

import sqlalchemy as sa
from alembic.config import Config
from alembic.script import ScriptDirectory


def _script():
    return ScriptDirectory.from_config(Config("alembic.ini"))


def test_auth_migration_single_head_after_e7f8a9b0c1d2():
    heads = _script().get_heads()
    assert len(heads) == 1
    rev = _script().get_revision(heads[0])
    assert rev.down_revision == "e7f8a9b0c1d2"


def test_auth_tables_created_on_fresh_sqlite(tmp_path):
    from alembic import command

    url = f"sqlite:///{tmp_path}/auth_test.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")

    eng = sa.create_engine(url)
    try:
        names = set(sa.inspect(eng).get_table_names())
        assert {"refresh_tokens", "email_otps"} <= names
        user_cols = {c["name"] for c in sa.inspect(eng).get_columns("users")}
        assert {
            "email_verified_at",
            "failed_login_count",
            "locked_until",
            "password_changed_at",
            "google_sub",
        } <= user_cols
    finally:
        eng.dispose()
