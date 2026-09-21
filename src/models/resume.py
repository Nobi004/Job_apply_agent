"""Resume library models — user-uploaded role-targeted resumes."""

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text

from .base import Base


class Resume(Base):
    """An uploaded resume with parsed data and ATS history."""

    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    label = Column(Text)
    role_tag = Column(Text)
    original_filename = Column(Text)
    mime = Column(String(100))
    storage_path = Column(Text, nullable=False)
    sha256 = Column(String(64), nullable=False, index=True)
    parsed_json = Column(JSON, nullable=True)
    parse_source = Column(String(10), default="pending")
    ats_last_score = Column(Float, nullable=True)
    ats_checked_at = Column(DateTime, nullable=True)
    is_primary = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )
