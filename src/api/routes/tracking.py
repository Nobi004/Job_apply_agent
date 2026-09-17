"""Tracking API Routes — lifecycle tracking and analytics."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...db import get_db
from ...tracking.analytics import TrackingAnalytics
from ..deps import get_current_user_id

router = APIRouter()


@router.get("/tracking/events")
def get_tracking_events(
    event_name: str = Query(None, description="Filter by event name"),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get events from the in-process event bus."""
    analytics = TrackingAnalytics(db, user_id=user_id)
    events = analytics.get_bus_events(event_name)
    return {"events": events, "count": len(events)}


@router.get("/tracking/lifecycle")
def get_lifecycle_summary(
    days: int = Query(90, description="Lookback period in days"),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get application lifecycle summary for current user."""
    analytics = TrackingAnalytics(db, user_id=user_id)
    return analytics.get_lifecycle_summary(days)


@router.get("/tracking/outcomes")
def get_outcomes_summary(
    days: int = Query(90, description="Lookback period in days"),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get outcome analytics for current user."""
    analytics = TrackingAnalytics(db, user_id=user_id)
    return analytics.get_outcome_summary(days)


@router.get("/tracking/funnel")
def get_conversion_funnel(
    days: int = Query(90, description="Lookback period in days"),
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get conversion funnel for current user."""
    analytics = TrackingAnalytics(db, user_id=user_id)
    return analytics.get_conversion_funnel(days)


@router.get("/tracking/applications/{application_id}/timeline")
def get_application_timeline(
    application_id: int,
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Get event timeline for a specific application (404 if not owned)."""
    from fastapi import HTTPException

    from ...repositories.application_repo import ApplicationRepository

    owner = ApplicationRepository(db).get_by_id(application_id, user_id=user_id)
    if owner is None:
        raise HTTPException(status_code=404, detail="Application not found")
    analytics = TrackingAnalytics(db, user_id=user_id)
    return {"timeline": analytics.get_event_timeline(application_id)}
