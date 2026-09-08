from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Text,
)
from sqlalchemy.orm import relationship

from .base import Base


class Company(Base):
    """Company information."""

    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(Text, nullable=False, unique=True)
    domain = Column(Text)
    industry = Column(Text)
    size_min = Column(Integer)
    size_max = Column(Integer)
    location = Column(Text)
    website = Column(Text)
    ats_type = Column(Text)  # greenhouse, lever, ashby, workday, etc.
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )

    jobs = relationship("Job", back_populates="company_rel")


class Job(Base):
    """Enhanced job listing with structured requirements."""

    __tablename__ = "jobs_v2"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, index=True, nullable=True)  # NULL = global/shared job
    title = Column(Text, nullable=False)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="SET NULL"), index=True)
    company_name = Column(Text, nullable=False)  # Denormalized for quick access
    location = Column(Text)
    url = Column(Text, unique=True, index=True)
    source = Column(Text, index=True)
    description = Column(Text)
    salary_min = Column(Float)
    salary_max = Column(Float)
    salary_currency = Column(Text, default="USD")
    remote = Column(Boolean, default=False)
    employment_type = Column(Text)  # full-time, part-time, contract, freelance
    seniority_level = Column(Text)  # junior, mid, senior, lead, staff, principal
    requires_sponsorship = Column(Boolean)
    requires_degree = Column(Boolean)
    min_experience_years = Column(Float)
    tags = Column(Text)  # Comma-separated

    # Fit scores (computed by JobFitScorer)
    role_fit = Column(Float, default=0)
    skill_fit = Column(Float, default=0)
    experience_fit = Column(Float, default=0)
    seniority_fit = Column(Float, default=0)
    location_fit = Column(Float, default=0)
    compensation_fit = Column(Float, default=0)
    domain_fit = Column(Float, default=0)
    company_fit = Column(Float, default=0)
    sponsorship_fit = Column(Float, default=0)
    career_growth = Column(Float, default=0)
    total_score = Column(Float, default=0, index=True)

    # Metadata
    applied_at = Column(DateTime)
    first_seen_at = Column(DateTime)
    last_seen_at = Column(DateTime)
    times_seen = Column(Integer, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    company_rel = relationship("Company", back_populates="jobs")
    requirements = relationship("JobRequirement", back_populates="job", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="job")


class JobRequirement(Base):
    """Structured job requirement."""

    __tablename__ = "job_requirements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("jobs_v2.id", ondelete="CASCADE"), nullable=False)
    category = Column(Text)  # required, preferred, nice_to_have
    skill_name = Column(Text, nullable=False)
    min_years = Column(Float)
    is_required = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    job = relationship("Job", back_populates="requirements")
