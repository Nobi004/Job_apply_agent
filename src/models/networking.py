from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Text,
)
from sqlalchemy.orm import relationship

from .base import Base


class Contact(Base):
    """Contact person at a company."""

    __tablename__ = "contacts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="SET NULL"))
    company_name = Column(Text)  # Denormalized for quick access
    name = Column(Text, nullable=False)
    role = Column(Text)  # recruiter, hiring_manager, engineer, referral
    email = Column(Text)
    linkedin_url = Column(Text)
    notes = Column(Text)
    discovery_source = Column(Text, default="manual")  # manual, linkedin, referral, job_posting
    last_contacted_at = Column(DateTime)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    messages = relationship("OutreachMessage", back_populates="contact")


class OutreachMessage(Base):
    """Outreach message sent or drafted."""

    __tablename__ = "outreach_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    contact_id = Column(Integer, ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False, index=True)
    application_id = Column(Integer, ForeignKey("applications_v2.id", ondelete="SET NULL"), index=True)
    message_type = Column(Text, nullable=False)  # recruiter_intro, referral_request, follow_up, thank_you
    subject = Column(Text)
    body = Column(Text, nullable=False)
    status = Column(Text, default="draft")  # draft, approved, sent, responded
    sent_at = Column(DateTime)
    responded_at = Column(DateTime)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    contact = relationship("Contact", back_populates="messages")


class Interview(Base):
    """Interview tracking."""

    __tablename__ = "interviews"

    id = Column(Integer, primary_key=True, autoincrement=True)
    application_id = Column(Integer, ForeignKey("applications_v2.id", ondelete="CASCADE"), nullable=False, index=True)
    interview_type = Column(Text)  # phone_screen, technical, behavioral, final
    scheduled_at = Column(DateTime)
    duration_minutes = Column(Integer)
    interviewer_name = Column(Text)
    interviewer_role = Column(Text)
    preparation_notes = Column(Text)  # Generated interview prep
    questions_generated = Column(Text)  # JSON list of likely questions
    outcome = Column(Text)  # passed, failed, pending
    feedback = Column(Text)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )


class FollowUpSchedule(Base):
    """Follow-up schedule persisted to database."""

    __tablename__ = "followup_schedules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, nullable=False, index=True)
    contact_id = Column(Integer, ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False)
    contact_name = Column(Text, nullable=False)
    company = Column(Text)
    job_title = Column(Text)
    outreach_type = Column(Text, default="follow_up")
    scheduled_date = Column(DateTime, nullable=False)
    priority = Column(Text, default="medium")  # low, medium, high, urgent
    status = Column(Text, default="pending")  # pending, sent, completed, skipped, overdue
    message_template = Column(Text)
    notes = Column(Text)
    sent_at = Column(DateTime)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
