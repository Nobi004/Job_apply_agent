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


class CandidateProfile(Base):
    """Candidate's main profile."""

    __tablename__ = "candidate_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True, unique=True)
    name = Column(Text, nullable=False)
    email = Column(Text, nullable=False)
    phone = Column(Text)
    location = Column(Text)
    title = Column(Text)
    summary = Column(Text)
    years_experience = Column(Float)
    requires_sponsorship = Column(Boolean, default=False)
    willing_to_relocate = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    skills = relationship("CandidateSkill", back_populates="candidate", cascade="all, delete-orphan")
    experiences = relationship("CandidateExperience", back_populates="candidate", cascade="all, delete-orphan")
    projects = relationship("CandidateProject", back_populates="candidate", cascade="all, delete-orphan")
    education = relationship("CandidateEducation", back_populates="candidate", cascade="all, delete-orphan")
    preferences = relationship("CareerPreference", back_populates="candidate", cascade="all, delete-orphan")


class CandidateSkill(Base):
    """A skill the candidate possesses."""

    __tablename__ = "candidate_skills"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_id = Column(Integer, ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    name = Column(Text, nullable=False)
    category = Column(Text)  # e.g., "language", "framework", "tool", "domain"
    proficiency = Column(Text)  # e.g., "beginner", "intermediate", "advanced", "expert"
    years_experience = Column(Float)
    is_primary = Column(Boolean, default=False)
    truth_level = Column(Text, default="USER_PROVIDED")  # VERIFIED, USER_PROVIDED, INFERRED
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    candidate = relationship("CandidateProfile", back_populates="skills")


class CandidateExperience(Base):
    """Work experience entry."""

    __tablename__ = "candidate_experiences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_id = Column(Integer, ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    company = Column(Text, nullable=False)
    role = Column(Text, nullable=False)
    location = Column(Text)
    start_date = Column(Text)  # ISO format or "YYYY-MM"
    end_date = Column(Text)  # NULL if current
    is_current = Column(Boolean, default=False)
    description = Column(Text)
    truth_level = Column(Text, default="USER_PROVIDED")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    candidate = relationship("CandidateProfile", back_populates="experiences")
    achievements = relationship("ExperienceAchievement", back_populates="experience", cascade="all, delete-orphan")


class ExperienceAchievement(Base):
    """Specific achievement within a role."""

    __tablename__ = "experience_achievements"

    id = Column(Integer, primary_key=True, autoincrement=True)
    experience_id = Column(Integer, ForeignKey("candidate_experiences.id", ondelete="CASCADE"), nullable=False)
    description = Column(Text, nullable=False)
    metric = Column(Text)  # e.g., "$250K+", "3x improvement", "10K users"
    truth_level = Column(Text, default="USER_PROVIDED")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    experience = relationship("CandidateExperience", back_populates="achievements")


class CandidateProject(Base):
    """Project entry."""

    __tablename__ = "candidate_projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_id = Column(Integer, ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    name = Column(Text, nullable=False)
    description = Column(Text)
    url = Column(Text)
    technologies = Column(Text)  # Comma-separated
    metrics = Column(Text)  # e.g., "10K users, $50K revenue"
    truth_level = Column(Text, default="USER_PROVIDED")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    candidate = relationship("CandidateProfile", back_populates="projects")


class CandidateEducation(Base):
    """Education entry."""

    __tablename__ = "candidate_education"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_id = Column(Integer, ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    institution = Column(Text, nullable=False)
    degree = Column(Text, nullable=False)
    field = Column(Text)
    graduation_year = Column(Integer)
    truth_level = Column(Text, default="USER_PROVIDED")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    candidate = relationship("CandidateProfile", back_populates="education")


class CareerPreference(Base):
    """Candidate's job preferences."""

    __tablename__ = "career_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_id = Column(Integer, ForeignKey("candidate_profiles.id", ondelete="CASCADE"), nullable=False)
    preferred_roles = Column(Text)  # Comma-separated
    min_salary = Column(Float)
    salary_currency = Column(Text, default="USD")
    remote_only = Column(Boolean, default=False)
    preferred_locations = Column(Text)  # Comma-separated
    min_company_size = Column(Integer)
    max_company_size = Column(Integer)
    preferred_industries = Column(Text)  # Comma-separated
    excluded_companies = Column(Text)  # Comma-separated
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )

    candidate = relationship("CandidateProfile", back_populates="preferences")
