"""Integration command log endpoints — view your AI connector command history.

Users can see every command executed through ChatGPT or Claude on their behalf,
with filtering by client, tool, and status.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from ...models.integration_command_log import IntegrationCommandLog
from ..deps import get_current_user, get_db

router = APIRouter(prefix="/integrations/logs", tags=["integrations"])


class CommandLogResponse(BaseModel):
    id: int
    user_id: int
    client: str
    tool_name: str
    arguments: Optional[str]
    result_summary: Optional[str]
    status: str
    error_message: Optional[str]
    duration_ms: Optional[int]
    ip_address: Optional[str]
    created_at: Optional[datetime]

    model_config = {"from_attributes": True}


@router.get("", response_model=list[CommandLogResponse])
def list_command_logs(
    client: Optional[str] = Query(None, description="Filter by client: 'chatgpt' or 'claude'"),
    tool_name: Optional[str] = Query(None, description="Filter by tool name"),
    status: Optional[str] = Query(None, description="Filter by status: 'success' or 'error'"),
    limit: int = Query(50, description="Maximum results", ge=1, le=100),
    current_user=Depends(get_current_user),
    db=Depends(get_db),
):
    """List the current user's AI connector command history."""
    query = db.query(IntegrationCommandLog).filter(IntegrationCommandLog.user_id == current_user.id)
    if client:
        query = query.filter(IntegrationCommandLog.client == client)
    if tool_name:
        query = query.filter(IntegrationCommandLog.tool_name == tool_name)
    if status:
        query = query.filter(IntegrationCommandLog.status == status)
    logs = query.order_by(IntegrationCommandLog.created_at.desc()).limit(limit).all()
    return [CommandLogResponse.model_validate(log) for log in logs]


@router.get("/{log_id}", response_model=CommandLogResponse)
def get_command_log(
    log_id: int,
    current_user=Depends(get_current_user),
    db=Depends(get_db),
):
    """Get details of a single command log entry."""
    log = (
        db.query(IntegrationCommandLog)
        .filter(
            IntegrationCommandLog.id == log_id,
            IntegrationCommandLog.user_id == current_user.id,
        )
        .first()
    )
    if not log:
        raise HTTPException(status_code=404, detail="Command log not found")
    return CommandLogResponse.model_validate(log)
