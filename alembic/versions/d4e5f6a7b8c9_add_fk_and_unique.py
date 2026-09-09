"""add uq_user_job and user FKs (minimal dual-engine)"""
from alembic import op
import sqlalchemy as sa

revision = "d4e5f6a7b8c9"
down_revision = "c8d9e0f1a2b3"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    dialect = bind.dialect.name
    inspector = sa.inspect(bind)

    # Unique user+job — idempotent checkfirst
    try:
        indexes = [i["name"] for i in inspector.get_indexes("user_job_states")] if inspector.has_table("user_job_states") else []
    except Exception:
        indexes = []
    if "uq_user_job" not in indexes:
        if dialect == "sqlite":
            # sqlite: create unique index (UniqueConstraint requires index)
            op.create_index("uq_user_job", "user_job_states", ["user_id", "job_id"], unique=True)
        else:
            op.create_unique_constraint("uq_user_job", "user_job_states", ["user_id", "job_id"])

    # Helper: ensure user_id column exists and FK missing then create
    def _ensure_fk(table, fk_name, ondelete):
        if not inspector.has_table(table):
            return
        # column check
        cols = [c["name"] for c in inspector.get_columns(table)]
        if "user_id" not in cols:
            # add nullable column to avoid breaking existing rows; index for lookup
            op.add_column(table, sa.Column("user_id", sa.Integer(), nullable=True))
            try:
                op.create_index(f"ix_{table}_user_id", table, ["user_id"])
            except Exception:
                pass
            # need fresh inspector cache
            try:
                inspector.clear_cache()
            except Exception:
                pass
        # FK existence check (by name or by constrained column)
        try:
            fks = inspector.get_foreign_keys(table)
        except Exception:
            fks = []
        if any(fk.get("name") == fk_name for fk in fks):
            return
        if any("user_id" in fk.get("constrained_columns", []) and fk.get("referred_table") == "users" for fk in fks):
            return
        with op.batch_alter_table(table) as batch:
            try:
                batch.create_foreign_key(fk_name, "users", ["user_id"], ["id"], ondelete=ondelete)
            except Exception:
                pass  # idempotent on replay

    _ensure_fk("contacts", "fk_contacts_user_id_users", "CASCADE")
    _ensure_fk("followup_schedules", "fk_followups_user_id_users", "CASCADE")
    _ensure_fk("outcomes", "fk_outcomes_user_id_users", "SET NULL")
    _ensure_fk("agent_policies", "fk_policies_user_id_users", "CASCADE")


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    dialect = bind.dialect.name
    # drop unique/index if exists
    try:
        indexes = [i["name"] for i in inspector.get_indexes("user_job_states")] if inspector.has_table("user_job_states") else []
    except Exception:
        indexes = []
    if "uq_user_job" in indexes:
        if dialect == "sqlite":
            op.drop_index("uq_user_job", table_name="user_job_states")
        else:
            try:
                op.drop_constraint("uq_user_job", "user_job_states", type_="unique")
            except Exception:
                try:
                    op.drop_index("uq_user_job", table_name="user_job_states")
                except Exception:
                    pass
    # drop FKs if they exist
    for tbl, fk_name in [
        ("agent_policies", "fk_policies_user_id_users"),
        ("outcomes", "fk_outcomes_user_id_users"),
        ("followup_schedules", "fk_followups_user_id_users"),
        ("contacts", "fk_contacts_user_id_users"),
    ]:
        if not inspector.has_table(tbl):
            continue
        try:
            fks = inspector.get_foreign_keys(tbl)
        except Exception:
            fks = []
        if not any(fk.get("name") == fk_name for fk in fks):
            # also skip if no user_id FK at all
            if not any("user_id" in fk.get("constrained_columns", []) for fk in fks):
                continue
        with op.batch_alter_table(tbl) as batch:
            try:
                batch.drop_constraint(fk_name, type_="foreignkey")
            except Exception:
                pass
