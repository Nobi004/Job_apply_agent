"""Utility functions for job search agent."""
import hashlib
import re
from datetime import datetime
from typing import Optional


def generate_job_id(title: str, company: str, url: str) -> str:
    """Generate a unique job ID from title, company, and URL."""
    content = f"{title.lower().strip()}|{company.lower().strip()}|{url.lower().strip()}"
    return hashlib.md5(content.encode()).hexdigest()


def make_job_key(job: dict) -> str:
    """Build a stable deduplication key for a job record."""
    title = str(job.get("title", "") or "").strip().lower()
    company = str(job.get("company", "") or "").strip().lower()
    url = str(job.get("url", "") or "").strip().lower()

    if url:
        return f"url:{url}"
    if title and company:
        return f"title:{title}|company:{company}"
    if title:
        return f"title:{title}"
    if company:
        return f"company:{company}"
    return generate_job_id(title or "untitled", company or "unknown", url or "n/a")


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
