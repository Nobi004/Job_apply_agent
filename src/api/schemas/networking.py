"""Networking API schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class ContactCreate(BaseModel):
    """Create contact request."""

    name: str
    role: Optional[str] = ""
    company_name: Optional[str] = ""
    email: Optional[str] = ""
    linkedin_url: Optional[str] = ""
    notes: Optional[str] = ""


class ContactResponse(BaseModel):
    """Contact response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    role: Optional[str] = None
    company_name: Optional[str] = None
    email: Optional[str] = None
    linkedin_url: Optional[str] = None
    notes: Optional[str] = None
    discovery_source: Optional[str] = None
    last_contacted_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class OutreachRequest(BaseModel):
    """Generate outreach message request."""

    contact_name: str
    company: Optional[str] = ""
    job_title: Optional[str] = ""
    outreach_type: str = "recruiter_intro"


class OutreachResponse(BaseModel):
    """Outreach message response."""

    subject: Optional[str] = None
    body: str
    outreach_type: str
    tone: str
    personalization_score: float
    suggestions: List[str] = []


class FollowUpResponse(BaseModel):
    """Follow-up schedule response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    contact_name: str
    company: Optional[str] = None
    job_title: Optional[str] = None
    scheduled_date: datetime
    priority: str
    status: str


class FollowUpCreate(BaseModel):
    """Create follow-up request."""

    contact_id: int
    contact_name: str
    company: Optional[str] = ""
    job_title: Optional[str] = ""
    priority: str = "medium"
    notes: Optional[str] = ""


class InterviewPrepResponse(BaseModel):
    """Interview prep kit response."""

    company: str
    role: str
    behavioral_count: int
    technical_count: int
    technical_topics: List[str]
    checklist_count: int
    tips_count: int
    questions: List[dict] = []
    checklist: List[str] = []
    day_of_tips: List[str] = []
    method: str = 'Local preparation templates; no paid AI'
