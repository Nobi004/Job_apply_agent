"""Tracking API Routes — lifecycle tracking and analytics."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ...db import get_db
from ...tracking.analytics import TrackingAnalytics

router = APIRouter()


@router.get("/tracking/events")
def get_tracking_events(
    event_name: str = Query(None, description="Filter by event name"),
    db: Session = Depends(get_db),
):
    """Get events from the in-process event bus."""
    analytics = TrackingAnalytics(db)
    events = analytics.get_bus_events(event_name)
    return {"events": events, "count": len(events)}


@router.get("/tracking/lifecycle")
def get_lifecycle_summary(
    days: int = Query(90, description="Lookback period in days"),
    db: Session = Depends(get_db),
):
    """Get application lifecycle summary."""
    analytics = TrackingAnalytics(db)
    return analytics.get_lifecycle_summary(days)


@router.get("/tracking/outcomes")
def get_outcomes_summary(
    days: int = Query(90, description="Lookback period in days"),
    db: Session = Depends(get_db),
):
    """Get outcome analytics."""
    analytics = TrackingAnalytics(db)
    return analytics.get_outcome_summary(days)


@router.get("/tracking/funnel")
def get_conversion_funnel(
    days: int = Query(90, description="Lookback period in days"),
    db: Session = Depends(get_db),
):
    """Get conversion funnel from discovery to outcome."""
    analytics = TrackingAnalytics(db)
    return analytics.get_conversion_funnel(days)


@router.get("/tracking/applications/{application_id}/timeline")
def get_application_timeline(
    application_id: int,
    db: Session = Depends(get_db),
):
    """Get event timeline for a specific application."""
    analytics = TrackingAnalytics(db)
    return {"timeline": analytics.get_event_timeline(application_id)}
