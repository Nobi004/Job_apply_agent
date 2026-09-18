"""Staff identity models — separate from customer User."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text

from .base import Base


def _utcnow():
    return datetime.now(timezone.utc)


class AdminPrincipal(Base):
    __tablename__ = "admin_principals"

    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    display_name = Column(String(255), default="")
    is_active = Column(Boolean, default=True)
    roles = Column(Text, default="owner")  # comma-separated role names (sprint)
    totp_secret = Column(String(64), default="")
    totp_enabled = Column(Boolean, default=False)
    pending_totp_secret = Column(String(64), default="")
    created_at = Column(DateTime, default=_utcnow)


class AdminSession(Base):
    __tablename__ = "admin_sessions"

    id = Column(Integer, primary_key=True)
    principal_id = Column(Integer, ForeignKey("admin_principals.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    created_at = Column(DateTime, default=_utcnow)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    step_up_at = Column(DateTime, nullable=True)
    last_seen_at = Column(DateTime, nullable=True)
    ip_address = Column(String(64), default="")


class AdminRecoveryCode(Base):
    __tablename__ = "admin_recovery_codes"

    id = Column(Integer, primary_key=True)
    principal_id = Column(Integer, ForeignKey("admin_principals.id", ondelete="CASCADE"), nullable=False, index=True)
    code_hash = Column(String(128), nullable=False)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
