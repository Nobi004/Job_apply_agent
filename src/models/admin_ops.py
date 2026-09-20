"""Admin command + usage ledger models."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint

from .base import Base


def _utcnow():
    return datetime.now(timezone.utc)


class AdminCommand(Base):
    __tablename__ = "admin_commands"
    __table_args__ = (UniqueConstraint("requester_id", "idempotency_key", name="uq_admin_command_requester_key"),)

    id = Column(Integer, primary_key=True)
    command_type = Column(String(100), nullable=False, index=True)
    target_json = Column(Text, default="{}")
    payload_json = Column(Text, default="{}")
    payload_hash = Column(String(64), nullable=False)
    reason_code = Column(String(50), default="")
    case_id = Column(String(100), default="")
    expected_version = Column(Integer, default=0)
    idempotency_key = Column(String(200), nullable=False, index=True)
    requester_id = Column(Integer, ForeignKey("admin_principals.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(30), default="pending")  # pending/approved/executing/executed/rejected/failed
    result_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=_utcnow)


class ApprovalDecision(Base):
    __tablename__ = "approval_decisions"

    id = Column(Integer, primary_key=True)
    command_id = Column(Integer, ForeignKey("admin_commands.id", ondelete="CASCADE"), nullable=False, index=True)
    approver_id = Column(Integer, ForeignKey("admin_principals.id", ondelete="SET NULL"), nullable=True)
    decision = Column(String(20), nullable=False)  # approve/reject
    reason = Column(Text, default="")
    created_at = Column(DateTime, default=_utcnow)


class UsageOperation(Base):
    __tablename__ = "usage_operations"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    meter = Column(String(100), nullable=False, index=True)
    operation_key = Column(String(200), nullable=False, unique=True)
    status = Column(String(30), default="reserved")
    units = Column(Integer, default=1)
    created_at = Column(DateTime, default=_utcnow)


class UsageLedgerEntry(Base):
    __tablename__ = "usage_ledger_entries"

    id = Column(Integer, primary_key=True)
    operation_id = Column(Integer, ForeignKey("usage_operations.id", ondelete="SET NULL"), nullable=True)
    user_id = Column(Integer, nullable=False, index=True)
    meter = Column(String(100), nullable=False)
    delta = Column(Integer, nullable=False)
    entry_type = Column(String(30), nullable=False)  # reserve/consume/release/compensate
    reason = Column(String(100), default="")
    actor = Column(String(100), default="")
    created_at = Column(DateTime, default=_utcnow)
