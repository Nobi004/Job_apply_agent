"""Integration command log model — audit trail for AI connector tool calls.

Every command a user executes through ChatGPT (Custom GPT Actions) or Claude
(MCP connector) is recorded here so users can audit exactly what the assistant
did on their behalf.

user_id has no foreign key: audit rows must survive subject deletion and must
never fail the action they record.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class IntegrationCommandLog(Base):
    """Record of a single AI connector tool invocation."""

    __tablename__ = "integration_command_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    client: Mapped[str] = mapped_column(Text, nullable=False, index=True)  # 'chatgpt' | 'claude'
    tool_name: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    arguments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # truncated/sanitized JSON
    result_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, index=True)  # 'success' | 'error'
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, default=datetime.utcnow, index=True)
