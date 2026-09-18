"""Versioned metric registry + computations (coverage + freshness first)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

REGISTRY = [
    {"id": "activation", "version": "v1", "name": "Activation (7d)", "grain": "user"},
    {"id": "wau", "version": "v1", "name": "Weekly active seekers", "grain": "user"},
    {"id": "empty_search_rate", "version": "v1", "name": "Empty-search rate", "grain": "search_run"},
    {
        "id": "interview_conversion_30d",
        "version": "v1",
        "name": "Interview conversion (30d mature)",
        "grain": "application",
    },
    {"id": "north_star", "version": "v1", "name": "Qualified interviews per active seeker", "grain": "user-month"},
]


def _utcnow():
    return datetime.now(timezone.utc)


def compute(db, metric_id: str) -> dict:
    from ..models.application import Application
    from ..models.search_run import SearchRun
    from ..models.user import User

    now = _utcnow()
    if metric_id == "activation":
        since = now - timedelta(days=7)
        denom = (
            db.query(User).filter(User.created_at >= since).count()
            if hasattr(User, "created_at")
            else db.query(User).count()
        )
        num = db.query(Application).count()
        return {"numerator": min(num, denom), "denominator": denom, "coverage": 100 if denom else 0}
    if metric_id == "wau":
        since = now - timedelta(days=7)
        denom = db.query(User).count()
        num = (
            db.query(Application).filter(Application.created_at >= since).count()
            if hasattr(Application, "created_at")
            else 0
        )
        return {"numerator": num, "denominator": denom, "coverage": 100 if denom else 0}
    if metric_id == "empty_search_rate":
        runs = db.query(SearchRun).order_by(SearchRun.id.desc()).limit(500).all()
        denom = len(runs)
        num = sum(1 for r in runs if int(getattr(r, "jobs_matched", 0) or 0) == 0)
        return {"numerator": num, "denominator": denom, "coverage": 100 if denom else 0}
    if metric_id == "interview_conversion_30d":
        cutoff = now - timedelta(days=30)
        apps = db.query(Application).all()
        mature = [a for a in apps if getattr(a, "created_at", None) is None or a.created_at < cutoff]
        denom = len(mature)
        iv = sum(
            1
            for a in mature
            if str(getattr(a.status, "value", a.status)) in ("interview", "technical", "final", "offer", "accepted")
        )
        known = sum(1 for a in mature if str(getattr(a.status, "value", a.status)) not in ("discovered", "qualified"))
        return {"numerator": iv, "denominator": denom, "coverage": int(100 * known / denom) if denom else 0}
    if metric_id == "north_star":
        users = db.query(User).count()
        apps = db.query(Application).all()
        opps = sum(
            1
            for a in apps
            if str(getattr(a.status, "value", a.status)) in ("interview", "technical", "final", "offer", "accepted")
        )
        return {
            "numerator": opps,
            "denominator": users,
            "coverage": 50,
            "note": "verified vs self-reported split in Phase 3",
        }
    raise KeyError(metric_id)
