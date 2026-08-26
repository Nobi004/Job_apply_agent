"""Pydantic schemas for API request/response validation."""
from .job import JobResponse, JobListResponse, JobSearchRequest
from .application import ApplicationResponse, ApplicationCreate, StatusUpdate
from .career import AnalyticsResponse, StrategyResponse, RecommendationResponse
from .networking import ContactCreate, ContactResponse, OutreachRequest, OutreachResponse
from .policy import PolicyResponse, PolicyUpdate

__all__ = [
    "JobResponse", "JobListResponse", "JobSearchRequest",
    "ApplicationResponse", "ApplicationCreate", "StatusUpdate",
    "AnalyticsResponse", "StrategyResponse", "RecommendationResponse",
    "ContactCreate", "ContactResponse", "OutreachRequest", "OutreachResponse",
    "PolicyResponse", "PolicyUpdate",
]
