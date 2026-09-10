"""create phase 1 tables

Revision ID: 001
Revises:
Create Date: 2026-08-26
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = "001"
down_revision = "001_canonical"
branch_labels = None
depends_on = None


def _has_table(name: str) -> bool:
    bind = op.get_bind()
    inspector = sa.inspect(bind) if bind is not None else None
    try:
        return inspector.has_table(name) if inspector is not None else False
    except Exception:
        return False


def upgrade() -> None:
    # === Candidate Tables ===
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

    # === Company Table ===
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

    # === Job Table (v2) ===
    op.create_table(
        "jobs_v2",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id")),
        sa.Column("company_name", sa.Text(), nullable=False),
        sa.Column("location", sa.Text()),
        sa.Column("url", sa.Text(), unique=True),
        sa.Column("source", sa.Text()),
        sa.Column("description", sa.Text()),
        sa.Column("salary_min", sa.Float()),
        sa.Column("salary_max", sa.Float()),
        sa.Column("salary_currency", sa.Text(), server_default="USD"),
        sa.Column("remote", sa.Boolean(), default=False),
        sa.Column("employment_type", sa.Text()),
        sa.Column("seniority_level", sa.Text()),
        sa.Column("requires_sponsorship", sa.Boolean()),
        sa.Column("requires_degree", sa.Boolean()),
        sa.Column("min_experience_years", sa.Float()),
        sa.Column("tags", sa.Text()),
        # Fit scores
        sa.Column("role_fit", sa.Float(), server_default="0"),
        sa.Column("skill_fit", sa.Float(), server_default="0"),
        sa.Column("experience_fit", sa.Float(), server_default="0"),
        sa.Column("seniority_fit", sa.Float(), server_default="0"),
        sa.Column("location_fit", sa.Float(), server_default="0"),
        sa.Column("compensation_fit", sa.Float(), server_default="0"),
        sa.Column("domain_fit", sa.Float(), server_default="0"),
        sa.Column("company_fit", sa.Float(), server_default="0"),
        sa.Column("sponsorship_fit", sa.Float(), server_default="0"),
        sa.Column("career_growth", sa.Float(), server_default="0"),
        sa.Column("total_score", sa.Float(), server_default="0"),
        # Status
        sa.Column("applied", sa.Boolean(), default=False),
        sa.Column("applied_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index("idx_jobs_v2_url", "jobs_v2", ["url"])
    op.create_index("idx_jobs_v2_company", "jobs_v2", ["company_name"])
    op.create_index("idx_jobs_v2_score", "jobs_v2", ["total_score"])

    op.create_table(
        "job_requirements",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("jobs_v2.id"), nullable=False),
        sa.Column("category", sa.Text()),
        sa.Column("skill_name", sa.Text(), nullable=False),
        sa.Column("min_years", sa.Float()),
        sa.Column("is_required", sa.Boolean(), default=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # === Application Table (v2) ===
    application_status_enum = sa.Enum(
        "discovered", "qualified", "shortlisted", "prepared",
        "ready_to_apply", "applied", "screening", "interview",
        "technical", "final", "offer", "accepted", "rejected", "withdrawn",
        name="applicationstatus",
    )
    application_status_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "applications_v2",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("jobs_v2.id"), nullable=False),
        sa.Column("status", application_status_enum, server_default="discovered"),
        sa.Column("resume_path", sa.Text()),
        sa.Column("cover_letter_path", sa.Text()),
        sa.Column("resume_version", sa.Text()),
        sa.Column("quality_score", sa.Integer()),
        sa.Column("notes", sa.Text()),
        sa.Column("applied_at", sa.DateTime()),
        sa.Column("response_at", sa.DateTime()),
        sa.Column("interview_at", sa.DateTime()),
        sa.Column("offer_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "application_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications_v2.id"), nullable=False),
        sa.Column("from_status", sa.Text()),
        sa.Column("to_status", sa.Text(), nullable=False),
        sa.Column("trigger", sa.Text()),
        sa.Column("details", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "application_documents",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications_v2.id"), nullable=False),
        sa.Column("doc_type", sa.Text(), nullable=False),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("quality_score", sa.Integer()),
        sa.Column("truth_level", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    # === Networking Tables ===
    # contacts — idempotent guard (replay-safe if 001_initial already created it)
    if not _has_table("contacts"):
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
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications_v2.id")),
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
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications_v2.id"), nullable=False),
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

    # === Policy & Outcome Tables ===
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
        sa.Column("application_id", sa.Integer(), sa.ForeignKey("applications_v2.id"), nullable=False),
        sa.Column("final_status", sa.Text()),
        sa.Column("response_time_days", sa.Integer()),
        sa.Column("interview_count", sa.Integer(), server_default="0"),
        sa.Column("offer_salary", sa.Float()),
        sa.Column("rejection_reason", sa.Text()),
        sa.Column("lessons_learned", sa.Text()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("outcomes")
    op.drop_table("agent_policies")
    op.drop_table("interviews")
    op.drop_table("outreach_messages")
    if _has_table("contacts"):
        op.drop_table("contacts")
    op.drop_table("application_documents")
    op.drop_table("application_events")
    op.drop_table("applications_v2")
    op.drop_table("job_requirements")
    op.drop_index("idx_jobs_v2_score", table_name="jobs_v2")
    op.drop_index("idx_jobs_v2_company", table_name="jobs_v2")
    op.drop_index("idx_jobs_v2_url", table_name="jobs_v2")
    op.drop_table("jobs_v2")
    op.drop_table("companies")
    op.drop_table("career_preferences")
    op.drop_table("candidate_education")
    op.drop_table("candidate_projects")
    op.drop_table("experience_achievements")
    op.drop_table("candidate_experiences")
    op.drop_table("candidate_skills")
    op.drop_table("candidate_profiles")
