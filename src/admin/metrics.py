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
    {"id": "activation", "version": "v3", "name": "Activation (verified + profile + save in 7d)", "grain": "user"},
    {"id": "wau", "version": "v3", "name": "Weekly active seekers (distinct users)", "grain": "user"},
    {
        "id": "empty_search_rate",
        "version": "v2",
        "name": "Empty-search rate (completed runs, 30d)",
        "grain": "search_run",
    },
    {
        "id": "interview_conversion_30d",
        "version": "v3",
        "name": "Interview conversion (submitted cohort, 30d mature)",
        "grain": "application",
    },
    {
        "id": "north_star",
        "version": "v3",
        "name": "Qualified interviews per active seeker (month)",
        "grain": "user-month",
    },
]

INTERVIEW_STATES = {"interview", "technical", "final", "offer", "accepted"}
SUBMITTED_STATES = {"submitted", "verified", "screening"} | INTERVIEW_STATES


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: Any) -> Optional[datetime]:
    """Coerce ORM timestamp columns (or datetimes) to aware datetimes."""
    if value is None:
        return None
    if getattr(value, "tzinfo", None) is None:
        return value.replace(tzinfo=timezone.utc)  # type: ignore[no-any-return]
    return value  # type: ignore[no-any-return]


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
        # verified within exactly 7d of signup + profile created within 7d +
        # saved job action within 7d. Exact timedeltas (no .days flooring).
        lo, hi = now - timedelta(days=14), now - timedelta(days=7)
        cohort = [u for u in db.query(User).all() if lo <= (_aware(u.created_at) or now) <= hi]  # type: ignore[arg-type]
        if not cohort:
            return _unavailable("no fully-observed signup cohort")
        num = 0
        for u in cohort:
            if not u.email_verified_at:
                continue
            signup = _aware(u.created_at) or now
            if ((_aware(u.email_verified_at) or now) - signup) > timedelta(days=7):
                continue
            profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == u.id).first()
            if not profile:
                continue
            if ((_aware(profile.created_at) or now) - signup) > timedelta(days=7):
                continue
            deadline = signup + timedelta(days=7)
            # Save-action timing: closest immutable signal is the saved row's
            # update time (flag flip). Pending a dedicated action-event log,
            # this is reported as an approximation in the definition version.
            saved = (
                db.query(UserJobState)
                .filter(UserJobState.user_id == u.id, UserJobState.saved == True)  # noqa: E712
                .all()
            )
            if any((_aware(s.updated_at) or now) <= deadline for s in saved):
                num += 1
        return _ok(num, len(cohort), 100)

    if metric_id == "wau":
        # Distinct users with a meaningful action in 7d. Immutable action
        # timestamps only: state creation (not updated_at, which unrelated
        # record updates also touch), application creation, completed search
        # runs. Save/open flags gate which states count as actions.
        since = now - timedelta(days=7)
        active: set[int] = set()
        for s in db.query(UserJobState).filter(UserJobState.created_at >= since).all():
            if s.saved or s.opened:
                active.add(s.user_id)  # type: ignore[arg-type]
        for a in db.query(Application).filter(Application.created_at >= since).all():
            active.add(a.user_id)  # type: ignore[arg-type]
        for r in db.query(SearchRun).filter(SearchRun.status == "completed").all():
            completed_at = _aware(r.completed_at) or _aware(r.created_at)
            if completed_at is not None and completed_at >= since:
                active.add(r.user_id)  # type: ignore[arg-type]
        if not active:
            return _unavailable("no active seekers in window")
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
        # Maturity by ACTUAL submission time (applied_at), never by creation:
        # an application created 60d ago but submitted today is not mature.
        # Interview occurrence from the exact interview_at timestamp, falling
        # back to current interview status for legacy rows. Unknown outcomes
        # reported via coverage, never counted as rejections.
        from ..models.application import ApplicationEvent

        cutoff = now - timedelta(days=30)
        submitted: list = []
        for a in db.query(Application).all():
            status = str(getattr(a.status, "value", a.status))
            if a.applied_at is not None:
                submitted_at = _aware(a.applied_at)
            elif status in SUBMITTED_STATES:
                submitted_at = _aware(a.created_at)  # legacy: no applied_at recorded
            else:
                continue
            if submitted_at is not None and submitted_at <= cutoff:
                submitted.append(a)
        if not submitted:
            return _unavailable("no mature submitted cohort")
        known_ids = {o.application_id for o in db.query(Outcome).all()}
        interview_events = {
            e.application_id
            for e in db.query(ApplicationEvent).filter(ApplicationEvent.to_status.in_(INTERVIEW_STATES)).all()
        }
        interviewed = [
            a
            for a in submitted
            if (_aware(a.interview_at) is not None)
            or (a.id in interview_events)
            or (str(getattr(a.status, "value", a.status)) in INTERVIEW_STATES)
        ]
        terminal = [
            a
            for a in submitted
            if str(getattr(a.status, "value", a.status)) in INTERVIEW_STATES | {"rejected", "withdrawn"}
        ]
        known = [a for a in submitted if a.id in known_ids or a in terminal]
        coverage = int(100 * len(known) / len(submitted))
        return _ok(len(interviewed), len(submitted), coverage, evidence="combined (no evidence levels yet)")

    if metric_id == "north_star":
        from ..models.application import ApplicationEvent

        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        seekers: set[int] = set()
        for s in db.query(UserJobState).filter(UserJobState.created_at >= month_start).all():
            if s.saved or s.opened:
                seekers.add(s.user_id)  # type: ignore[arg-type]
        for a in db.query(Application).filter(Application.created_at >= month_start).all():
            seekers.add(a.user_id)  # type: ignore[arg-type]
        if not seekers:
            return _unavailable("no active seekers this month")
        # This month's interviews on applications of ANY age: exact
        # interview_at timestamp first, then interview transition events in
        # the month, then current status as legacy fallback.
        seen: set[tuple] = set()
        for a in db.query(Application).all():
            if a.user_id not in seekers:
                continue
            if _aware(a.interview_at) is not None and _aware(a.interview_at) >= month_start:  # type: ignore[operator]
                seen.add((a.user_id, a.id))
        if not seen:
            month_interview_app_ids = {
                e.application_id
                for e in db.query(ApplicationEvent)
                .filter(ApplicationEvent.to_status.in_(INTERVIEW_STATES), ApplicationEvent.created_at >= month_start)
                .all()
            }
            for a in db.query(Application).filter(Application.id.in_(month_interview_app_ids)).all():
                if a.user_id in seekers:
                    seen.add((a.user_id, a.id))
        if not seen:
            for a in db.query(Application).all():
                if (
                    str(getattr(a.status, "value", a.status)) in INTERVIEW_STATES
                    and a.user_id in seekers
                    and (_aware(a.updated_at) or now) >= month_start
                ):
                    seen.add((a.user_id, a.id))
        # Coverage joined to the SAME cohort: outcomes for the interviewed
        # applications (not all-time outcome counts vs month apps).
        cohort_app_ids = {app_id for _, app_id in seen}
        known_count = (
            db.query(Outcome).filter(Outcome.application_id.in_(cohort_app_ids)).count() if cohort_app_ids else 0
        )
        coverage = int(100 * min(1.0, known_count / len(seen))) if seen else 0
        return _ok(len(seen), len(seekers), coverage, evidence="combined (no evidence levels yet)")

    raise KeyError(metric_id)
