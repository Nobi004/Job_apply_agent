"""Resume library tests — migration first (TDD)."""

import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")
os.environ.setdefault("TESTING", "true")

import sqlalchemy as sa
from alembic.config import Config
from alembic.script import ScriptDirectory


def _script():
    return ScriptDirectory.from_config(Config("alembic.ini"))


def test_resume_migration_single_head():
    heads = _script().get_heads()
    assert len(heads) == 1
    rev = _script().get_revision(heads[0])
    assert rev.down_revision == "e4a8157b381f"


def test_resume_tables_created_on_fresh_sqlite(tmp_path):
    from alembic import command

    url = f"sqlite:///{tmp_path}/resumes_test.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")

    eng = sa.create_engine(url)
    try:
        names = set(sa.inspect(eng).get_table_names())
        assert "resumes" in names
        cols = {c["name"] for c in sa.inspect(eng).get_columns("resumes")}
        assert {"user_id", "sha256", "parsed_json", "is_primary"} <= cols
        doc_cols = {c["name"] for c in sa.inspect(eng).get_columns("application_documents")}
        assert "source_resume_id" in doc_cols
    finally:
        eng.dispose()
