"""Reconcile migrated schema with SQLAlchemy models (v2 tables).

Revision ID: e7f8a9b0c1d2
Revises: d4e5f6a7b8c9

The canonical chain builds legacy `jobs` / `applications` / `policies`
tables, but all application code maps to `jobs_v2` / `applications_v2` /
`agent_policies` (verified via `alembic check` against Base.metadata).
This migration converges the database to the models: it creates the v2
tables, repoints child FKs at them, adds model columns the chain missed
(`candidate_profiles.user_id`, `outcomes.updated_at`), and drops the
dead legacy tables. Pre-release: no production data exists.
"""

import sqlalchemy as sa

from alembic import op
from src.models.application import ApplicationStatus

revision = "e7f8a9b0c1d2"
down_revision = "d4e5f6a7b8c9"
branch_labels = None
depends_on = None

# PG enum labels are derived from the model enum itself so the type
# always matches what the application writes.
status_enum = sa.Enum(ApplicationStatus, name="applicationstatus")


def _repoint_fk(table, column, old_name, new_name, referent, ondelete):
    """Drop an FK and recreate it against another table.

    Migrations run against PostgreSQL in production; SQLite schemas come
    from create_all, so on SQLite we only add the new FK (batch drops by
    PG auto-name cannot work there, and batch failures surface at block
    exit where try/except cannot catch them).
    """
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table(table) as batch:
            batch.create_foreign_key(
                new_name, referent, [column], ["id"], ondelete=ondelete
            )
        return
    with op.batch_alter_table(table) as batch:
        batch.drop_constraint(old_name, type_="foreignkey")
        batch.create_foreign_key(
            new_name, referent, [column], ["id"], ondelete=ondelete
        )


def upgrade() -> None:
    # ── v2 tables (match current models) ──────────────────────────
    op.create_table(
        "jobs_v2",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column(
            "company_id",
            sa.Integer(),
            sa.ForeignKey("companies.id", ondelete="SET NULL"),
        ),
        sa.Column("company_name", sa.Text(), nullable=False),
        sa.Column("location", sa.Text()),
        sa.Column("url", sa.Text(), unique=True),
        sa.Column("source", sa.Text()),
        sa.Column("description", sa.Text()),
        sa.Column("salary_min", sa.Float()),
        sa.Column("salary_max", sa.Float()),
        sa.Column("salary_currency", sa.Text()),
        sa.Column("remote", sa.Boolean()),
        sa.Column("employment_type", sa.Text()),
        sa.Column("seniority_level", sa.Text()),
        sa.Column("requires_sponsorship", sa.Boolean()),
        sa.Column("requires_degree", sa.Boolean()),
        sa.Column("min_experience_years", sa.Float()),
        sa.Column("tags", sa.Text()),
        sa.Column("role_fit", sa.Float()),
        sa.Column("skill_fit", sa.Float()),
        sa.Column("experience_fit", sa.Float()),
        sa.Column("seniority_fit", sa.Float()),
        sa.Column("location_fit", sa.Float()),
        sa.Column("compensation_fit", sa.Float()),
        sa.Column("domain_fit", sa.Float()),
        sa.Column("company_fit", sa.Float()),
        sa.Column("sponsorship_fit", sa.Float()),
        sa.Column("career_growth", sa.Float()),
        sa.Column("total_score", sa.Float()),
        sa.Column("applied_at", sa.DateTime()),
        sa.Column("first_seen_at", sa.DateTime()),
        sa.Column("last_seen_at", sa.DateTime()),
        sa.Column("times_seen", sa.Integer()),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
    )
    op.create_index("ix_jobs_v2_user_id", "jobs_v2", ["user_id"])
    op.create_index("ix_jobs_v2_company_id", "jobs_v2", ["company_id"])
    op.create_index("ix_jobs_v2_url", "jobs_v2", ["url"], unique=True)
    op.create_index("ix_jobs_v2_source", "jobs_v2", ["source"])
    op.create_index("ix_jobs_v2_total_score", "jobs_v2", ["total_score"])
    op.create_index("ix_jobs_v2_created_at", "jobs_v2", ["created_at"])

    op.create_table(
        "applications_v2",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id",
            sa.Integer(),
            sa.ForeignKey("jobs_v2.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", status_enum, nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("resume_path", sa.Text()),
        sa.Column("cover_letter_path", sa.Text()),
        sa.Column("resume_version", sa.Text()),
        sa.Column("quality_score", sa.Integer()),
        sa.Column("notes", sa.Text()),
        sa.Column("applied_at", sa.DateTime()),
        sa.Column("response_at", sa.DateTime()),
        sa.Column("interview_at", sa.DateTime()),
        sa.Column("offer_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
    )
    op.create_index("ix_applications_v2_user_id", "applications_v2", ["user_id"])
    op.create_index("ix_applications_v2_job_id", "applications_v2", ["job_id"])
    op.create_index("ix_applications_v2_status", "applications_v2", ["status"])
    op.create_index("ix_applications_v2_created_at", "applications_v2", ["created_at"])

    # ── missing model columns ─────────────────────────────────────
    op.add_column("candidate_profiles", sa.Column("user_id", sa.Integer(), nullable=True))
    op.create_index(
        "ix_candidate_profiles_user_id",
        "candidate_profiles",
        ["user_id"],
        unique=True,
    )
    with op.batch_alter_table("candidate_profiles") as batch:
        batch.create_foreign_key(
            "fk_candidate_profiles_user_id_users",
            "users",
            ["user_id"],
            ["id"],
            ondelete="SET NULL",
        )
    op.add_column("outcomes", sa.Column("updated_at", sa.DateTime()))

    # ── repoint child FKs to v2 tables ────────────────────────────
    _repoint_fk(
        "job_requirements",
        "job_id",
        "job_requirements_job_id_fkey",
        "fk_job_requirements_job_id_jobs_v2",
        "jobs_v2",
        "CASCADE",
    )
    _repoint_fk(
        "user_job_states",
        "job_id",
        "user_job_states_job_id_fkey",
        "fk_user_job_states_job_id_jobs_v2",
        "jobs_v2",
        "CASCADE",
    )
    _repoint_fk(
        "application_documents",
        "application_id",
        "application_documents_application_id_fkey",
        "fk_application_documents_application_id_applications_v2",
        "applications_v2",
        "CASCADE",
    )
    _repoint_fk(
        "application_events",
        "application_id",
        "application_events_application_id_fkey",
        "fk_application_events_application_id_applications_v2",
        "applications_v2",
        "CASCADE",
    )
    _repoint_fk(
        "interviews",
        "application_id",
        "interviews_application_id_fkey",
        "fk_interviews_application_id_applications_v2",
        "applications_v2",
        "CASCADE",
    )
    _repoint_fk(
        "outcomes",
        "application_id",
        "outcomes_application_id_fkey",
        "fk_outcomes_application_id_applications_v2",
        "applications_v2",
        "CASCADE",
    )
    _repoint_fk(
        "outreach_messages",
        "application_id",
        "outreach_messages_application_id_fkey",
        "fk_outreach_messages_application_id_applications_v2",
        "applications_v2",
        "SET NULL",
    )

    # ── drop dead legacy tables (nothing maps to them) ────────────
    op.drop_table("jobs")
    op.drop_table("applications")
    op.drop_table("policies")


def downgrade() -> None:
    # Recreate legacy tables (defs from 001_canonical).
    op.create_table(
        "jobs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("company_name", sa.String(255), nullable=False),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("url", sa.String(2000), nullable=True, unique=True),
        sa.Column("source", sa.String(100), nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("remote", sa.Boolean, nullable=True),
        sa.Column("tags", sa.String(1000), nullable=True),
        sa.Column("total_score", sa.Float, server_default="0"),
        sa.Column("applied", sa.Boolean, server_default="0"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_table(
        "applications",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("job_id", sa.Integer, nullable=False),
        sa.Column("status", sa.String(50), server_default="draft"),
        sa.Column("resume_path", sa.String(500), nullable=True),
        sa.Column("cover_letter_path", sa.String(500), nullable=True),
        sa.Column("resume_version", sa.Text(), nullable=True),
        sa.Column("quality_score", sa.Integer, nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("applied_at", sa.DateTime, nullable=True),
        sa.Column("response_at", sa.DateTime, nullable=True),
        sa.Column("interview_at", sa.DateTime, nullable=True),
        sa.Column("offer_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_table(
        "policies",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("max_applications_per_day", sa.Integer, server_default="20"),
        sa.Column("min_match_score", sa.Float, server_default="70"),
        sa.Column("min_salary", sa.Float, nullable=True),
        sa.Column("remote_only", sa.Boolean, server_default="1"),
        sa.Column("require_human_approval", sa.Boolean, server_default="1"),
        sa.Column("is_active", sa.Boolean, server_default="1"),
    )

    # Repoint child FKs back to legacy tables (original PG auto-names).
    _repoint_fk(
        "job_requirements",
        "job_id",
        "fk_job_requirements_job_id_jobs_v2",
        "job_requirements_job_id_fkey",
        "jobs",
        None,
    )
    _repoint_fk(
        "user_job_states",
        "job_id",
        "fk_user_job_states_job_id_jobs_v2",
        "user_job_states_job_id_fkey",
        "jobs",
        None,
    )
    _repoint_fk(
        "application_documents",
        "application_id",
        "fk_application_documents_application_id_applications_v2",
        "application_documents_application_id_fkey",
        "applications",
        None,
    )
    _repoint_fk(
        "application_events",
        "application_id",
        "fk_application_events_application_id_applications_v2",
        "application_events_application_id_fkey",
        "applications",
        None,
    )
    _repoint_fk(
        "interviews",
        "application_id",
        "fk_interviews_application_id_applications_v2",
        "interviews_application_id_fkey",
        "applications",
        None,
    )
    _repoint_fk(
        "outcomes",
        "application_id",
        "fk_outcomes_application_id_applications_v2",
        "outcomes_application_id_fkey",
        "applications",
        None,
    )
    _repoint_fk(
        "outreach_messages",
        "application_id",
        "fk_outreach_messages_application_id_applications_v2",
        "outreach_messages_application_id_fkey",
        "applications",
        None,
    )

    # Drop added columns (FK/index first where applicable).
    with op.batch_alter_table("candidate_profiles") as batch:
        batch.drop_constraint("fk_candidate_profiles_user_id_users", type_="foreignkey")
    op.drop_index("ix_candidate_profiles_user_id", table_name="candidate_profiles")
    op.drop_column("candidate_profiles", "user_id")
    op.drop_column("outcomes", "updated_at")

    # Drop v2 tables and the PG enum type.
    op.drop_index("ix_applications_v2_created_at", table_name="applications_v2")
    op.drop_index("ix_applications_v2_status", table_name="applications_v2")
    op.drop_index("ix_applications_v2_job_id", table_name="applications_v2")
    op.drop_index("ix_applications_v2_user_id", table_name="applications_v2")
    op.drop_table("applications_v2")
    status_enum.drop(op.get_bind(), checkfirst=True)
    op.drop_index("ix_jobs_v2_created_at", table_name="jobs_v2")
    op.drop_index("ix_jobs_v2_total_score", table_name="jobs_v2")
    op.drop_index("ix_jobs_v2_source", table_name="jobs_v2")
    op.drop_index("ix_jobs_v2_url", table_name="jobs_v2")
    op.drop_index("ix_jobs_v2_company_id", table_name="jobs_v2")
    op.drop_index("ix_jobs_v2_user_id", table_name="jobs_v2")
    op.drop_table("jobs_v2")
