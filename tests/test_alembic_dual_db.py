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


def test_all_deletion_swept_tables_registered():
    # Every table the privacy-deletion sweep touches must be registered in
    # Base.metadata via src.models alone (no reliance on route import order),
    # otherwise create_all-based test DBs miss the table and deletion fails.
    import src.models  # noqa: F401  (registration side effect is the point)
    from src.models.base import Base

    for table in (
        "domain_events",
        "resumes",
        "refresh_tokens",
        "email_otps",
        "users",
        "applications_v2",
        "jobs_v2",
        "user_job_states",
        "support_cases",
        "export_jobs",
        "usage_operations",
        "usage_ledger_entries",
        "audit_logs",
    ):
        assert table in Base.metadata.tables, f"{table} not registered — import it in src/models/__init__.py"


def test_001_initial_idempotent_sqlite(tmp_path):
    # 1) Static guard check: 001_canonical.py is the canonical root migration
    text = pathlib.Path("alembic/versions/001_canonical.py").read_text(encoding="utf-8")
    has_checkfirst = "checkfirst" in text
    has_inspector_guard = "has_table" in text and "inspector" in text
    assert has_checkfirst or has_inspector_guard, "001_canonical.py missing checkfirst/inspector guard"

    # 2) Runtime idempotence: run alembic upgrade head twice on sqlite file -> second must not raise "already exists"
    from alembic.config import Config
    from alembic import command

    url = f"sqlite:///{tmp_path / 'check.db'}"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    command.upgrade(cfg, "head")  # second upgrade must be no-op
