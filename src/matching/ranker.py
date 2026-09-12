"""Deterministic job ranking.

Applies a weighted formula combining match score, freshness, novelty,
and preference alignment to produce a final_rank for each job.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, List


def _is_fresh(job: Dict) -> bool:
    """True if the job was posted within the last 7 days."""
    posted = job.get("posted_at") or job.get("created_at")
    if not posted:
        return True  # unknown → treat as fresh
    if isinstance(posted, str):
        try:
            posted = datetime.fromisoformat(posted.replace("Z", "+00:00")).replace(tzinfo=None)
        except (ValueError, TypeError):
            return True
    if not isinstance(posted, datetime):
        return True
    if posted.tzinfo is not None:
        # Scrapers return mixed naive/aware datetimes; comparing either
        # against an aware now() raises. Normalize to naive UTC first.
        posted = posted.astimezone(timezone.utc).replace(tzinfo=None)
    return (datetime.now(timezone.utc).replace(tzinfo=None) - posted) < timedelta(days=7)


def _preference_bonus(job: Dict, preferred_roles: str, preferred_locations: str) -> float:
    """Score 0-30 based on how well the job matches user preferences."""
    bonus = 0.0
    title_lower = (job.get("title", "") or "").lower()
    location_lower = (job.get("location", "") or "").lower()
    remote = job.get("remote", False)

    # Role match: +20
    if preferred_roles:
        for role in preferred_roles.split(","):
            role = role.strip().lower()
            if role and role in title_lower:
                bonus += 20.0
                break

    # Location match: +10
    if preferred_locations:
        for loc in preferred_locations.split(","):
            loc = loc.strip().lower()
            if loc and (loc in location_lower or (remote and "remote" in loc)):
                bonus += 10.0
                break
    elif remote:
        bonus += 5.0

    return min(bonus, 30.0)


def rank_jobs(
    jobs: List[Dict],
    preferred_roles: str = "",
    preferred_locations: str = "",
) -> List[Dict]:
    """Sort jobs by final_score descending.

    Formula:
        final_score = match_score * 0.70
                    + freshness   * 0.10
                    + novelty     * 0.10
                    + preference  * 0.10

    All components normalized to 0-100 scale.
    """
    for job in jobs:
        match_score = job.get("match_score", 0.0)

        freshness = 100.0 if _is_fresh(job) else 50.0

        times_seen = job.get("times_seen", 0)
        novelty = 100.0 if times_seen == 0 else 30.0

        preference = _preference_bonus(job, preferred_roles, preferred_locations)

        job["final_score"] = round(
            match_score * 0.70 + freshness * 0.10 + novelty * 0.10 + preference * 0.10,
            1,
        )

    jobs.sort(key=lambda j: j.get("final_score", 0), reverse=True)
    return jobs
