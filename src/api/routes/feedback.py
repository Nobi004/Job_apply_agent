"""Feedback API Routes — match feedback and calibration."""

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ...db import get_db
from ...events.triggers import Events, event_bus
from ...learning.calibration import CalibrationEngine
from ...repositories.feedback_repo import FeedbackRepository
from ..deps import get_current_candidate_id, get_current_user_id

router = APIRouter()


class FeedbackCreateRequest(BaseModel):
    match_id: int
    job_id: int
    rating: int = Field(..., ge=1, le=5)
    application_id: Optional[int] = None
    recommendation_followed: Optional[int] = None
    reason: Optional[str] = None
    missing_signals: Optional[str] = None
    preferred_action: Optional[str] = None


@router.post("/career/feedback")
def create_feedback(
    request: FeedbackCreateRequest,
    user_id: int = Depends(get_current_user_id),
    candidate_id: int = Depends(get_current_candidate_id),
    db: Session = Depends(get_db),
):
    """Record match feedback for calibration."""
    repo = FeedbackRepository(db)
    fb = repo.create(
        user_id=user_id,
        candidate_id=candidate_id,
        match_id=request.match_id,
        job_id=request.job_id,
        rating=request.rating,
        application_id=request.application_id,
        recommendation_followed=request.recommendation_followed,
        reason=request.reason,
        missing_signals=request.missing_signals,
        preferred_action=request.preferred_action,
    )

    event_bus.emit(
        Events.MATCH_FEEDBACK,
        data={
            "feedback_id": fb.id,
            "match_id": request.match_id,
            "job_id": request.job_id,
            "rating": request.rating,
        },
        source="FeedbackAPI",
    )

    return {"id": fb.id, "status": "recorded"}


@router.get("/career/feedback/stats")
def get_feedback_stats(
    user_id: int = Depends(get_current_user_id),
    candidate_id: int = Depends(get_current_candidate_id),
    db: Session = Depends(get_db),
):
    """Get feedback statistics for current user."""
    repo = FeedbackRepository(db)
    return {
        "average_rating": repo.get_average_rating(candidate_id=candidate_id),
        "action_distribution": repo.get_action_distribution(candidate_id=candidate_id),
        "recommendation_rate": repo.get_recommendation_rate(candidate_id=candidate_id),
        "missing_signals": repo.get_missing_signals_summary(candidate_id=candidate_id),
    }


@router.post("/career/calibrate")
def run_calibration(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Run calibration from own outcomes and feedback only."""
    engine = CalibrationEngine(db, user_id=user_id)
    result = engine.calibrate_all()
    return result


@router.get("/career/calibration/weights")
def get_calibration_weights(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get current learned weights (own scope)."""
    engine = CalibrationEngine(db, user_id=user_id)
    return engine.get_weights()
