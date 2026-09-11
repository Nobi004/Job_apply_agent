"""Utility functions for job search agent."""

import hashlib
import re
from datetime import datetime
from typing import Dict, Optional
from urllib.parse import urlparse, urlunparse


def generate_job_id(title: str, company: str, url: str) -> str:
    """Generate a unique job ID from title, company, and URL."""
    content = f"{title.lower().strip()}|{company.lower().strip()}|{url.lower().strip()}"
    return hashlib.md5(content.encode(), usedforsecurity=False).hexdigest()


def make_job_key(job: Dict) -> str:
    """Generate a deduplication key for a job dict."""
    title = job.get("title", "").lower().strip()
    company = job.get("company", "").lower().strip()
    url = normalize_url(job.get("url", ""))
    return generate_job_id(title, company, url)


def normalize_url(url: str) -> str:
    """Normalize a URL by stripping trailing slash, query params, and hash."""
    if not url:
        return ""
    parsed = urlparse(url.strip())
    # Strip query params and fragment, normalize path
    path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (
            parsed.scheme,
            parsed.netloc.lower(),
            path,
            "",  # params
            "",  # query
            "",  # fragment
        )
    )


def clean_html(text: str) -> str:
    """Remove HTML tags from text."""
    clean = re.compile("<.*?>")
    return re.sub(clean, "", text)


def truncate_text(text: str, max_length: int = 200) -> str:
    """Truncate text to max_length with ellipsis."""
    if len(text) <= max_length:
        return text
    return text[: max_length - 3] + "..."


def format_salary(salary: Optional[str]) -> str:
    """Format salary string for display."""
    if not salary:
        return "Not specified"
    return salary.strip()


def is_remote(location: Optional[str], tags: Optional[list] = None) -> bool:
    """Check if a job is remote based on location and tags."""
    remote_keywords = ["remote", "anywhere", "worldwide", "distributed"]
    if location:
        location_lower = location.lower()
        if any(kw in location_lower for kw in remote_keywords):
            return True
    if tags:
        tags_lower = [t.lower() for t in tags]
        if any(kw in tags_lower for kw in remote_keywords):
            return True
    return False


def format_date(date_str: Optional[str]) -> str:
    """Format date string for display."""
    if not date_str:
        return "Unknown"
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d")
    except (ValueError, AttributeError):
        return date_str
