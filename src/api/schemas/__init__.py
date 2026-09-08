"""Pydantic schemas for API request/response validation."""

from .application import ApplicationCreate, ApplicationResponse, StatusUpdate
from .career import AnalyticsResponse, RecommendationResponse, StrategyResponse
from .job import JobListResponse, JobResponse, JobSearchRequest
from .networking import ContactCreate, ContactResponse, OutreachRequest, OutreachResponse
from .policy import PolicyResponse, PolicyUpdate

__all__ = [
    "JobResponse",
    "JobListResponse",
    "JobSearchRequest",
    "ApplicationResponse",
    "ApplicationCreate",
    "StatusUpdate",
    "AnalyticsResponse",
    "StrategyResponse",
    "RecommendationResponse",
    "ContactCreate",
    "ContactResponse",
    "OutreachRequest",
    "OutreachResponse",
    "PolicyResponse",
    "PolicyUpdate",
]
