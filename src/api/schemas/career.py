"""Career intelligence API schemas."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class AnalyticsResponse(BaseModel):
    """Career analytics response."""

    total_applications: int = 0
    by_status: Dict[str, int] = {}
    conversion_rates: Dict[str, float] = {}
    response_time_avg_days: Optional[float] = None
    source_breakdown: Dict[str, int] = {}


class StrategyResponse(BaseModel):
    """Career strategy response."""

    insights: List[str] = []
    action_items: List[str] = []
    summary: str = ""
    timing_recommendation: Optional[str] = None


class RecommendationResponse(BaseModel):
    """Job recommendation response."""

    job_id: int
    title: str
    company: str
    interview_probability: float
    combined_score: float
    recommendation: str


class InterviewProbabilityResponse(BaseModel):
    """Interview probability prediction response."""

    job_id: int
    probability: float
    confidence: str
    factors: Dict[str, float] = {}
    recommendation: str


class CareerGraphResponse(BaseModel):
    """Career graph response."""

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    skill_gaps: List[str] = []
    recommended_moves: List[Dict[str, Any]] = []
