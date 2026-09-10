"""Canonical initial schema — all tables

Revision ID: 001_canonical
Revises: None
Create Date: 2026-09-10
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "001_canonical"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(name: str) -> bool:
    bind = op.get_bind()
    inspector = sa.inspect(bind) if bind is not None else None
    try:
        return inspector.has_table(name) if inspector is not None else False
    except Exception:
        return False


def upgrade() -> None:
    # === Core Auth & Audit (from 001_initial) ===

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

    # === Jobs & Applications (CANONICAL — no v2 suffix) ===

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

    # === Usage & Templates (from 001_initial) ===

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

    # === Candidate Profile Tables (from 001_create_phase1_tables_old) ===

    op.create_table(
        "candidate_profiles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text()),
        sa.Column("location", sa.Text()),
        sa.Column("title", sa.Text()),
        sa.Column("summary", sa.Text()),
        sa.Column("years_experience", sa.Float()),
        sa.Column("requires_sponsorship", sa.Boolean(), default=False),
        sa.Column("willing_to_relocate", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "candidate_skills",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidate_profiles.id"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("category", sa.Text()),
        sa.Column("proficiency", sa.Text()),
        sa.Column("years_experience", sa.Float()),
        sa.Column("is_primary", sa.Boolean(), default=False),
        sa.Column("truth_level", sa.Text(), server_default="USER_PROVIDED"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "candidate_experiences",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidate_profiles.id"), nullable=False),
        sa.Column("company", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("location", sa.Text()),
        sa.Column("start_date", sa.Text()),
        sa.Column("end_date", sa.Text()),
        sa.Column("is_current", sa.Boolean(), default=False),
        sa.Column("description", sa.Text()),
        sa.Column("truth_level", sa.Text(), server_default="USER_PROVIDED"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "experience_achievements",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("experience_id", sa.Integer(), sa.ForeignKey("candidate_experiences.id"), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("metric", sa.Text()),
        sa.Column("truth_level", sa.Text(), server_default="USER_PROVIDED"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "candidate_projects",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidate_profiles.id"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("url", sa.Text()),
        sa.Column("technologies", sa.Text()),
        sa.Column("metrics", sa.Text()),
        sa.Column("truth_level", sa.Text(), server_default="USER_PROVIDED"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "candidate_education",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidate_profiles.id"), nullable=False),
        sa.Column("institution", sa.Text(), nullable=False),
        sa.Column("degree", sa.Text(), nullable=False),
        sa.Column("field", sa.Text()),
        sa.Column("graduation_year", sa.Integer()),
        sa.Column("truth_level", sa.Text(), server_default="USER_PROVIDED"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "career_preferences",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidate_profiles.id"), nullable=False),
        sa.Column("preferred_roles", sa.Text()),
        sa.Column("min_salary", sa.Float()),
        sa.Column("salary_currency", sa.Text(), server_default="USD"),
        sa.Column("remote_only", sa.Boolean(), default=False),
        sa.Column("preferred_locations", sa.Text()),
        sa.Column("min_company_size", sa.Integer()),
        sa.Column("max_company_size", sa.Integer()),
        sa.Column("preferred_industries", sa.Text()),
        sa.Column("excluded_companies", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # === Company & Job Requirements (from 001_create_phase1_tables_old) ===

    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.Text(), nullable=False, unique=True),
        sa.Column("domain", sa.Text()),
        sa.Column("industry", sa.Text()),
        sa.Column("size_min", sa.Integer()),
        sa.Column("size_max", sa.Integer()),
        sa.Column("location", sa.Text()),
        sa.Column("website", sa.Text()),
        sa.Column("ats_type", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "job_requirements",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("jobs.id"), nullable=False),
        sa.Column("category", sa.Text()),
        sa.Column("skill_name", sa.Text(), nullable=False),
        sa.Column("min_years", sa.Float()),
        sa.Column("is_required", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # === Application Events & Documents (FK to applications, not applications_v2) ===

    op.create_table(
        "application_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("from_status", sa.Text()),
        sa.Column("to_status", sa.Text(), nullable=False),
        sa.Column("trigger", sa.Text()),
        sa.Column("details", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "application_documents",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("doc_type", sa.Text(), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("quality_score", sa.Integer()),
        sa.Column("truth_level", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # === Networking Tables (from 001_create_phase1_tables_old) ===

    op.create_table(
        "contacts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("role", sa.Text()),
        sa.Column("email", sa.Text()),
        sa.Column("linkedin_url", sa.Text()),
        sa.Column("notes", sa.Text()),
        sa.Column("last_contacted_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "outreach_messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("contact_id", sa.Integer(), sa.ForeignKey("contacts.id"), nullable=False),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id")),
        sa.Column("message_type", sa.Text(), nullable=False),
        sa.Column("subject", sa.Text()),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), server_default="draft"),
        sa.Column("sent_at", sa.DateTime()),
        sa.Column("responded_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "interviews",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("interview_type", sa.Text()),
        sa.Column("scheduled_at", sa.DateTime()),
        sa.Column("duration_minutes", sa.Integer()),
        sa.Column("interviewer_name", sa.Text()),
        sa.Column("interviewer_role", sa.Text()),
        sa.Column("preparation_notes", sa.Text()),
        sa.Column("questions_generated", sa.Text()),
        sa.Column("outcome", sa.Text()),
        sa.Column("feedback", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # === Policy & Outcome Tables (from 001_create_phase1_tables_old) ===

    op.create_table(
        "agent_policies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidate_profiles.id"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("max_applications_per_day", sa.Integer(), server_default="10"),
        sa.Column("min_match_score", sa.Float(), server_default="70"),
        sa.Column("min_salary", sa.Float()),
        sa.Column("remote_only", sa.Boolean(), default=False),
        sa.Column("allowed_roles", sa.Text()),
        sa.Column("excluded_companies", sa.Text()),
        sa.Column("require_human_approval", sa.Boolean(), default=True),
        sa.Column("auto_apply_if_score", sa.Float()),
        sa.Column("auto_apply_if_experience_fit", sa.Text()),
        sa.Column("is_active", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "outcomes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("final_status", sa.Text()),
        sa.Column("response_time_days", sa.Integer()),
        sa.Column("interview_count", sa.Integer(), server_default="0"),
        sa.Column("offer_salary", sa.Float()),
        sa.Column("rejection_reason", sa.Text()),
        sa.Column("lessons_learned", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )


def downgrade() -> None:
    for table in reversed([
        "outcomes", "agent_policies", "interviews", "outreach_messages",
        "contacts", "application_documents", "application_events",
        "job_requirements", "companies",
        "career_preferences", "candidate_education", "candidate_projects",
        "experience_achievements", "candidate_experiences", "candidate_skills",
        "candidate_profiles",
        "saved_searches", "market_snapshots", "outreach_templates",
        "user_usage", "policies",
        "applications", "jobs",
        "audit_logs", "subscriptions", "users",
    ]):
        if _has_table(table):
            op.drop_table(table)
