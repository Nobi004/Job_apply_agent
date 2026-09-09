"""Alembic dual-DB guard tests (Task 1)."""
import pathlib


def test_domain_event_in_metadata():
    # After alembic/env.py imports DomainEvent, Base.metadata must contain domain_events
    # Check static import in file (avoids alembic package name collision)
    text = pathlib.Path("alembic/env.py").read_text(encoding="utf-8")
    assert "from src.models.event import DomainEvent" in text, "DomainEvent not imported in alembic/env.py — add `from src.models.event import DomainEvent`"
    # Also verify runtime registration: after importing DomainEvent, Base.metadata must contain domain_events
    from src.models.base import Base
    # Import DomainEvent to ensure registration (env.py import does same at runtime)
    from src.models.event import DomainEvent  # noqa: F401
    assert "domain_events" in Base.metadata.tables


def test_001_initial_idempotent_sqlite(tmp_path):
    # 1) Static guard check: 001_initial.py must guard jobs/contacts with checkfirst or inspector.has_table
    text = pathlib.Path("alembic/versions/001_initial.py").read_text(encoding="utf-8")
    has_checkfirst = "checkfirst" in text
    has_inspector_guard = "has_table" in text and "inspector" in text
    assert has_checkfirst or has_inspector_guard, "001_initial.py missing checkfirst/inspector guard for jobs/contacts"

    # 2) Runtime idempotence: run alembic upgrade head twice on sqlite file -> second must not raise "already exists"
    from alembic.config import Config
    from alembic import command

    url = f"sqlite:///{tmp_path / 'check.db'}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    command.upgrade(cfg, "head")  # second upgrade must be no-op
