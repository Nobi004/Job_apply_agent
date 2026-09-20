"""Migration lineage: exactly one head; clean SQLite upgrades to it."""
from alembic.config import Config
from alembic.script import ScriptDirectory


def _scripts():
    cfg = Config("alembic.ini")
    return ScriptDirectory.from_config(cfg)


def test_single_migration_head():
    heads = _scripts().get_heads()
    assert len(heads) == 1, f"expected one head, got: {heads}"


def test_clean_sqlite_upgrades_to_head(tmp_path):
    import sqlalchemy as sa
    from alembic import command
    from alembic.migration import MigrationContext

    db = tmp_path / "clean.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    command.upgrade(cfg, "head")
    engine = sa.create_engine(f"sqlite:///{db}")
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn)
        assert set(ctx.get_current_heads()) == set(_scripts().get_heads())
