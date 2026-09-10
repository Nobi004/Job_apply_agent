"""Initial migration — create all tables.

Revision ID: 001_initial
Revises: None
Create Date: 2026-08-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "001_initial"
down_revision: Union[str, None] = "001_canonical"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind) if bind is not None else None

    def _has_table(name: str) -> bool:
        try:
            return inspector.has_table(name) if inspector is not None else False
        except Exception:
            return False

    # Users
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("username", sa.String(100), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), server_default=""),
        sa.Column("is_active", sa.Boolean, server_default="1"),
        sa.Column("is_admin", sa.Boolean, server_default="0"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # Subscriptions
    op.create_table(
        "subscriptions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("plan", sa.String(50), server_default="free"),
        sa.Column("status", sa.String(50), server_default="active"),
        sa.Column("stripe_subscription_id", sa.String(255), nullable=True),
        sa.Column("stripe_customer_id", sa.String(255), nullable=True),
        sa.Column("monthly_applications", sa.Integer, server_default="0"),
        sa.Column("max_applications_per_month", sa.Integer, server_default="20"),
        sa.Column("price_monthly", sa.Float, server_default="0"),
        sa.Column("current_period_start", sa.DateTime, nullable=True),
        sa.Column("current_period_end", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])

    # Audit logs
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource", sa.String(100), nullable=False),
        sa.Column("resource_id", sa.String(100), nullable=True),
        sa.Column("details", sa.String(1000), server_default=""),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )

    # Jobs - idempotent guard (duplicate-root 001 replay-safe)
    if not _has_table("jobs"):
        try:
            op.create_table(
                "jobs",
                sa.Column("id", sa.Integer, primary_key=True),
                sa.Column("title", sa.String(500), nullable=False),
                sa.Column("company_name", sa.String(255), nullable=False),
                sa.Column("location", sa.String(255), nullable=True),
                sa.Column("url", sa.String(2000), nullable=True),
                sa.Column("source", sa.String(100), nullable=True),
                sa.Column("description", sa.Text, nullable=True),
                sa.Column("remote", sa.Boolean, nullable=True),
                sa.Column("tags", sa.String(1000), nullable=True),
                sa.Column("total_score", sa.Float, server_default="0"),
                sa.Column("applied", sa.Boolean, server_default="0"),
                sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
                checkfirst=True,
            )
        except TypeError:
            op.create_table(
                "jobs",
                sa.Column("id", sa.Integer, primary_key=True),
                sa.Column("title", sa.String(500), nullable=False),
                sa.Column("company_name", sa.String(255), nullable=False),
                sa.Column("location", sa.String(255), nullable=True),
                sa.Column("url", sa.String(2000), nullable=True),
                sa.Column("source", sa.String(100), nullable=True),
                sa.Column("description", sa.Text, nullable=True),
                sa.Column("remote", sa.Boolean, nullable=True),
                sa.Column("tags", sa.String(1000), nullable=True),
                sa.Column("total_score", sa.Float, server_default="0"),
                sa.Column("applied", sa.Boolean, server_default="0"),
                sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
            )

    # Applications
    op.create_table(
        "applications",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("job_id", sa.Integer, nullable=False),
        sa.Column("status", sa.String(50), server_default="draft"),
        sa.Column("resume_path", sa.String(500), nullable=True),
        sa.Column("cover_letter_path", sa.String(500), nullable=True),
        sa.Column("quality_score", sa.Integer, nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("applied_at", sa.DateTime, nullable=True),
        sa.Column("response_at", sa.DateTime, nullable=True),
        sa.Column("interview_at", sa.DateTime, nullable=True),
        sa.Column("offer_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )

    # Contacts - idempotent guard (duplicate-root replay-safe)
    if not _has_table("contacts"):
        try:
            op.create_table(
                "contacts",
                sa.Column("id", sa.Integer, primary_key=True),
                sa.Column("name", sa.String(255), nullable=False),
                sa.Column("role", sa.String(255), nullable=True),
                sa.Column("company_name", sa.String(255), nullable=True),
                sa.Column("email", sa.String(255), nullable=True),
                sa.Column("linkedin_url", sa.String(500), nullable=True),
                sa.Column("notes", sa.Text, nullable=True),
                sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
                checkfirst=True,
            )
        except TypeError:
            op.create_table(
                "contacts",
                sa.Column("id", sa.Integer, primary_key=True),
                sa.Column("name", sa.String(255), nullable=False),
                sa.Column("role", sa.String(255), nullable=True),
                sa.Column("company_name", sa.String(255), nullable=True),
                sa.Column("email", sa.String(255), nullable=True),
                sa.Column("linkedin_url", sa.String(500), nullable=True),
                sa.Column("notes", sa.Text, nullable=True),
                sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
            )

    # Policies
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

    # User usage tracking
    op.create_table(
        "user_usage",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("feature", sa.String(100), nullable=False),
        sa.Column("count", sa.Integer, server_default="1"),
        sa.Column("last_used", sa.DateTime, server_default=sa.func.now()),
        sa.Column("metadata", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_user_usage_user_id", "user_usage", ["user_id"])

    # Outreach templates
    op.create_table(
        "outreach_templates",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("channel", sa.String(50), nullable=False),
        sa.Column("subject_template", sa.String(500), nullable=True),
        sa.Column("body_template", sa.Text, nullable=False),
        sa.Column("tone", sa.String(50), server_default="professional"),
        sa.Column("variables", sa.JSON, nullable=True),
        sa.Column("is_active", sa.Boolean, server_default="1"),
        sa.Column("use_count", sa.Integer, server_default="0"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_outreach_templates_user_id", "outreach_templates", ["user_id"])

    # Market snapshots
    op.create_table(
        "market_snapshots",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("snapshot_date", sa.DateTime, nullable=False),
        sa.Column("total_jobs", sa.Integer, server_default="0"),
        sa.Column("top_skills", sa.JSON, nullable=True),
        sa.Column("avg_salary_min", sa.Float, nullable=True),
        sa.Column("avg_salary_max", sa.Float, nullable=True),
        sa.Column("remote_pct", sa.Float, nullable=True),
        sa.Column("visa_sponsorship_pct", sa.Float, nullable=True),
        sa.Column("source_breakdown", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_market_snapshots_date", "market_snapshots", ["snapshot_date"])

    # Saved searches
    op.create_table(
        "saved_searches",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("search_params", sa.JSON, nullable=False),
        sa.Column("alert_enabled", sa.Boolean, server_default="0"),
        sa.Column("alert_frequency", sa.String(50), server_default="daily"),
        sa.Column("last_alerted", sa.DateTime, nullable=True),
        sa.Column("result_count", sa.Integer, server_default="0"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_index("ix_saved_searches_user_id", "saved_searches", ["user_id"])


def downgrade() -> None:
    op.drop_table("saved_searches")
    op.drop_table("market_snapshots")
    op.drop_table("outreach_templates")
    op.drop_table("user_usage")
    op.drop_table("policies")
    op.drop_table("contacts")
    op.drop_table("applications")
    op.drop_table("jobs")
    op.drop_table("audit_logs")
    op.drop_table("subscriptions")
    op.drop_table("users")
