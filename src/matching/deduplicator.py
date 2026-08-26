"""Deduplication with exact hash and fuzzy similarity matching."""
from difflib import SequenceMatcher
from typing import List, Dict

from ..tracker.database import get_applied_urls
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

    unique = []
    for job in jobs:
        is_dup = False
        job_text = _job_fingerprint(job)

        for existing in unique:
            existing_text = _job_fingerprint(existing)
            similarity = SequenceMatcher(
                None, job_text, existing_text
            ).ratio()

            if similarity >= threshold:
                # Keep the one with more info
                if len(job.get("description", "")) > len(
                    existing.get("description", "")
                ):
                    unique.remove(existing)
                    unique.append(job)
                is_dup = True
                break

        if not is_dup:
            unique.append(job)

    return unique


def filter_applied(jobs: List[Dict]) -> List[Dict]:
    """Filter out jobs that have already been applied to."""
    applied = get_applied_urls()
    # Normalize applied URLs for comparison
    applied_normalized = {normalize_url(u) for u in applied}
    return [
        j for j in jobs
        if normalize_url(j.get("url", "")) not in applied_normalized
    ]


def _job_fingerprint(job: Dict) -> str:
    """Create a comparable fingerprint from title + company."""
    title = job.get("title", "").lower().strip()
    company = job.get("company", "").lower().strip()
    # Remove common noise words
    noise = {"engineer", "developer", "senior", "junior", "lead", "intern",
             "remote", "full-time", "part-time", "contract"}
    words = f"{title} {company}".split()
    meaningful = [w for w in words if w not in noise]
    return " ".join(meaningful) if meaningful else f"{title} {company}"
