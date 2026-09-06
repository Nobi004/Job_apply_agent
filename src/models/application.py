import enum
from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Text,
)
from sqlalchemy.orm import relationship

from .base import Base


class ApplicationStatus(enum.Enum):
    """Application lifecycle states."""

    DISCOVERED = "discovered"
    QUALIFIED = "qualified"
    SHORTLISTED = "shortlisted"
    PREPARED = "prepared"
    READY_TO_APPLY = "ready_to_apply"
    WAITING_FOR_REVIEW = "waiting_for_review"
    APPROVED = "approved"
    APPLIED = "applied"
    SUBMITTED = "submitted"
    VERIFIED = "verified"
    SCREENING = "screening"
    INTERVIEW = "interview"
    TECHNICAL = "technical"
    FINAL = "final"
    OFFER = "offer"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class Application(Base):
    """Application tracking with full lifecycle."""

    __tablename__ = "applications_v2"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    job_id = Column(Integer, ForeignKey("jobs_v2.id"), nullable=False, index=True)
    status = Column(Enum(ApplicationStatus), default=ApplicationStatus.DISCOVERED, index=True)
    resume_path = Column(Text)
    cover_letter_path = Column(Text)
    resume_version = Column(Text)  # Which resume variant was used
    quality_score = Column(Integer)  # 0-100 application quality score
    notes = Column(Text)
    applied_at = Column(DateTime)
    response_at = Column(DateTime)
    interview_at = Column(DateTime)
    offer_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    job = relationship("Job", back_populates="applications")
    events = relationship("ApplicationEvent", back_populates="application", cascade="all, delete-orphan")
    documents = relationship("ApplicationDocument", back_populates="application", cascade="all, delete-orphan")


class ApplicationEvent(Base):
    """Audit trail for application state changes."""

    __tablename__ = "application_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    application_id = Column(Integer, ForeignKey("applications_v2.id"), nullable=False)
    from_status = Column(Text)
    to_status = Column(Text, nullable=False)
    trigger = Column(Text)  # user_action, agent_action, system
    details = Column(Text)  # JSON details
    created_at = Column(DateTime, default=datetime.utcnow)

    application = relationship("Application", back_populates="events")


class ApplicationDocument(Base):
    """Documents generated for an application."""

    __tablename__ = "application_documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    application_id = Column(Integer, ForeignKey("applications_v2.id"), nullable=False)
    doc_type = Column(Text, nullable=False)  # resume, cover_letter, recruiter_message
    file_path = Column(Text, nullable=False)
    quality_score = Column(Integer)  # 0-100
    truth_level = Column(Text)  # VERIFIED, INFERRED, GENERATED
    created_at = Column(DateTime, default=datetime.utcnow)

    application = relationship("Application", back_populates="documents")
