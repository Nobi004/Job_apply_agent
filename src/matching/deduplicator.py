"""Deduplication with exact hash and fuzzy similarity matching."""

from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Dict, List

from ..utils.helpers import make_job_key, normalize_url


def deduplicate(jobs: List[Dict]) -> List[Dict]:
    """Exact deduplication by title+company+URL hash."""
    seen = set()
    unique = []
    for job in jobs:
        key = make_job_key(job)
        if key not in seen:
            seen.add(key)
            unique.append(job)
    return unique


def fuzzy_deduplicate(
    jobs: List[Dict],
    threshold: float = 0.65,
) -> List[Dict]:
    """
    Fuzzy deduplication using title+company similarity.

    Jobs with similarity above threshold are considered duplicates.
    Keeps the job with the longer description (more info).
    """
    if not jobs:
        return []

    # First do exact dedup
    jobs = deduplicate(jobs)

    unique: list[Dict] = []
    for job in jobs:
        is_dup = False
        job_text = _job_fingerprint(job)

        for existing in unique:
            existing_text = _job_fingerprint(existing)
            similarity = SequenceMatcher(None, job_text, existing_text).ratio()

            if similarity >= threshold:
                # Keep the one with more info
                if len(job.get("description", "")) > len(existing.get("description", "")):
                    unique.remove(existing)
                    unique.append(job)
                is_dup = True
                break

        if not is_dup:
            unique.append(job)

    return unique


def filter_applied(jobs: List[Dict], session=None) -> List[Dict]:
    """Filter out jobs that have already been applied to.

    Uses SQLAlchemy Application model if session provided,
    otherwise returns all jobs (safe fallback).
    """
    if session is None:
        return jobs
    from ..models.application import Application, ApplicationStatus
    from ..models.job import Job

    applied_jobs = (
        session.query(Job.url)
        .join(Application, Application.job_id == Job.id)
        .filter(
            Application.status.in_(
                [
                    ApplicationStatus.APPLIED,
                    ApplicationStatus.SUBMITTED,
                    ApplicationStatus.INTERVIEW,
                    ApplicationStatus.OFFER,
                    ApplicationStatus.ACCEPTED,
                ]
            )
        )
        .all()
    )
    applied_urls = {normalize_url(j.url) for j in applied_jobs if j.url}
    return [j for j in jobs if normalize_url(j.get("url", "")) not in applied_urls]


def _job_fingerprint(job: Dict) -> str:
    """Create a comparable fingerprint from title + company."""
    title = job.get("title", "").lower().strip()
    company = job.get("company", "").lower().strip()
    # Remove common noise words
    noise = {
        "engineer",
        "developer",
        "senior",
        "junior",
        "lead",
        "intern",
        "remote",
        "full-time",
        "part-time",
        "contract",
    }
    words = f"{title} {company}".split()
    meaningful = [w for w in words if w not in noise]
    return " ".join(meaningful) if meaningful else f"{title} {company}"


def filter_previously_seen(user_id: int, jobs: List[Dict], session) -> List[Dict]:
    """Remove jobs the user has already seen or ignored.

    For kept jobs, updates UserJobState (increments times_seen,
    refreshes last_seen_at). Skips jobs that are ignored.
    """
    from ..models.job import Job
    from ..models.user_job_state import UserJobState

    if not jobs:
        return []

    # Build URL → job_id map for the current job set
    job_urls = [j.get("url", "") for j in jobs if j.get("url")]
    if not job_urls:
        return jobs

    existing_jobs = session.query(Job).filter(Job.url.in_(job_urls)).all()
    url_to_job_id = {j.url: j.id for j in existing_jobs}

    # Fetch existing UserJobState records for this user
    job_ids = list(url_to_job_id.values())
    existing_states = {}
    if job_ids:
        states = (
            session.query(UserJobState)
            .filter(
                UserJobState.user_id == user_id,
                UserJobState.job_id.in_(job_ids),
            )
            .all()
        )
        existing_states = {s.job_id: s for s in states}

    kept = []
    for job in jobs:
        url = job.get("url", "")
        job_id = url_to_job_id.get(url)

        if job_id and job_id in existing_states:
            state = existing_states[job_id]
            # Skip ignored jobs
            if state.ignored:
                continue
            # Update seen count
            state.last_seen_at = datetime.now(timezone.utc)
            state.times_seen += 1
            job["times_seen"] = state.times_seen
        else:
            job["times_seen"] = 0

        kept.append(job)

    return kept
