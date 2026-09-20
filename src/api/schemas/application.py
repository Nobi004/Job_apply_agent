"""Application API schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class ApplicationResponse(BaseModel):
    """Application response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int
    status: str
    resume_path: Optional[str] = None
    cover_letter_path: Optional[str] = None
    quality_score: Optional[int] = None
    notes: Optional[str] = None
    applied_at: Optional[datetime] = None
    response_at: Optional[datetime] = None
    interview_at: Optional[datetime] = None
    offer_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    job_title: Optional[str] = None
    company_name: Optional[str] = None
    source_resume_id: Optional[int] = None


class ApplicationCreate(BaseModel):
    """Create application request."""

    job_id: int
    notes: Optional[str] = ""
    resume_id: Optional[int] = None


class StatusUpdate(BaseModel):
    """Update application status request."""

    status: str
    trigger: str = "user_action"
    details: Optional[str] = ""


class EventResponse(BaseModel):
    """Application event response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    from_status: Optional[str] = None
    to_status: str
    trigger: Optional[str] = None
    details: Optional[str] = None
    created_at: Optional[datetime] = None


class DocumentResponse(BaseModel):
    """Application document response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    doc_type: str
    file_path: str
    quality_score: Optional[int] = None
    truth_level: Optional[str] = None
    created_at: Optional[datetime] = None
