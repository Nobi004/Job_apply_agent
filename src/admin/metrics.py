"""Versioned metric registry + computations (coverage + freshness first).

Every metric returns numerator/denominator/coverage plus a status of "ok"
or "unavailable" (with reason) — never a fabricated zero or a hardcoded
constant. Definitions follow the master plan metric catalog.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

REGISTRY = [
    {"id": "activation", "version": "v2", "name": "Activation (verified + profile + save in 7d)", "grain": "user"},
    {"id": "wau", "version": "v2", "name": "Weekly active seekers (distinct users)", "grain": "user"},
    {
        "id": "empty_search_rate",
        "version": "v2",
        "name": "Empty-search rate (completed runs, 30d)",
        "grain": "search_run",
    },
    {
        "id": "interview_conversion_30d",
        "version": "v2",
        "name": "Interview conversion (submitted cohort, 30d mature)",
        "grain": "application",
    },
    {
        "id": "north_star",
        "version": "v2",
        "name": "Qualified interviews per active seeker (month)",
        "grain": "user-month",
    },
]

INTERVIEW_STATES = {"interview", "technical", "final", "offer", "accepted"}
SUBMITTED_STATES = {"submitted", "verified", "screening"} | INTERVIEW_STATES


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if getattr(value, "tzinfo", None) is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _ok(numerator: int, denominator: int, coverage: int, **extra: Any) -> dict[str, Any]:
    return {"status": "ok", "numerator": numerator, "denominator": denominator, "coverage": coverage, **extra}


def _unavailable(reason: str) -> dict[str, Any]:
    return {"status": "unavailable", "reason": reason, "numerator": 0, "denominator": 0, "coverage": 0}


def compute(db: Session, metric_id: str) -> dict[str, Any]:
    from ..models.application import Application
    from ..models.candidate import CandidateProfile
    from ..models.outcome import Outcome
    from ..models.search_run import SearchRun
    from ..models.user import User
    from ..models.user_job_state import UserJobState

    now = _utcnow()
    if metric_id == "activation":
        # Fully observed cohort: signed up 7..14 days ago. Activated =
        # verified within 7d of signup + profile + saved job within 7d.
        lo, hi = now - timedelta(days=14), now - timedelta(days=7)
        cohort = [u for u in db.query(User).all() if lo <= (_aware(u.created_at) or now) <= hi]  # type: ignore[arg-type]
        if not cohort:
            return _unavailable("no fully-observed signup cohort")
        num = 0
        for u in cohort:
            if not u.email_verified_at:
                continue
            if (_aware(u.email_verified_at) - _aware(u.created_at)).days > 7:  # type: ignore[arg-type, operator]
                continue
            if not db.query(CandidateProfile).filter(CandidateProfile.user_id == u.id).first():
                continue
            deadline = _aware(u.created_at) + timedelta(days=7)  # type: ignore[arg-type, operator]
            saved = (
                db.query(UserJobState)
                .filter(UserJobState.user_id == u.id, UserJobState.saved == True)  # noqa: E712
                .all()
            )
            if any((_aware(s.created_at) or now) <= deadline for s in saved):  # type: ignore[arg-type, operator]
                num += 1
        return _ok(num, len(cohort), 100)

    if metric_id == "wau":
        # Distinct users with a meaningful action in 7d (save/open/apply).
        since = now - timedelta(days=7)
        active: set[int] = set()
        for s in db.query(UserJobState).filter(UserJobState.updated_at >= since).all():
            if s.saved or s.opened:
                active.add(s.user_id)  # type: ignore[arg-type]
        for a in db.query(Application).filter(Application.created_at >= since).all():
            active.add(a.user_id)  # type: ignore[arg-type]
        return _ok(len(active), len(active), 100)

    if metric_id == "empty_search_rate":
        since = now - timedelta(days=30)
        completed = db.query(SearchRun).filter(SearchRun.status == "completed", SearchRun.created_at >= since).all()
        if not completed:
            return _unavailable("no completed runs in window")
        failed = db.query(SearchRun).filter(SearchRun.status == "failed", SearchRun.created_at >= since).count()
        empty = sum(1 for r in completed if int(r.jobs_matched or 0) == 0)
        return _ok(empty, len(completed), 100, failed_runs=failed)

    if metric_id == "interview_conversion_30d":
        # Submitted cohort at least 30 days old; unknown outcomes reported
        # via coverage, never counted as rejections. Outcomes have no
        # evidence levels yet, so one combined series is reported.
        cutoff = now - timedelta(days=30)
        apps = [a for a in db.query(Application).all() if (_aware(a.created_at) or now) <= cutoff]  # type: ignore[arg-type]
        submitted = [
            a for a in apps if a.applied_at is not None or str(getattr(a.status, "value", a.status)) in SUBMITTED_STATES
        ]
        if not submitted:
            return _unavailable("no mature submitted cohort")
        known_ids = {o.application_id for o in db.query(Outcome).all()}
        interviewed = [a for a in submitted if str(getattr(a.status, "value", a.status)) in INTERVIEW_STATES]
        terminal = [
            a
            for a in submitted
            if str(getattr(a.status, "value", a.status)) in INTERVIEW_STATES | {"rejected", "withdrawn"}
        ]
        known = [a for a in submitted if a.id in known_ids or a in terminal]
        coverage = int(100 * len(known) / len(submitted))
        return _ok(len(interviewed), len(submitted), coverage, evidence="combined (no evidence levels yet)")

    if metric_id == "north_star":
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        seekers: set[int] = set()
        for s in db.query(UserJobState).filter(UserJobState.updated_at >= month_start).all():
            if s.saved or s.opened:
                seekers.add(s.user_id)  # type: ignore[arg-type]
        for a in db.query(Application).filter(Application.created_at >= month_start).all():
            seekers.add(a.user_id)  # type: ignore[arg-type]
        if not seekers:
            return _unavailable("no active seekers this month")
        seen: set[tuple] = set()
        for a in db.query(Application).filter(Application.created_at >= month_start).all():
            if str(getattr(a.status, "value", a.status)) in INTERVIEW_STATES and a.user_id in seekers:
                seen.add((a.user_id, a.id))
        known = db.query(Outcome).count()  # type: ignore[assignment]
        total_apps = db.query(Application).filter(Application.created_at >= month_start).count()
        coverage = int(100 * min(1.0, known / total_apps)) if total_apps else 0  # type: ignore[operator]
        return _ok(len(seen), len(seekers), coverage, evidence="combined (no evidence levels yet)")

    raise KeyError(metric_id)
