import re
from typing import Dict


def clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_salary(text: str) -> str:
    match = re.search(r"\$[\d,]+k?\s*[-–]\s*\$[\d,]+k?", text, re.IGNORECASE)
    if match:
        return match.group(0)
    match = re.search(r"\$[\d,]+k?", text, re.IGNORECASE)
    if match:
        return match.group(0)
    return ""


def is_remote(title: str, description: str, location: str) -> bool:
    text = f"{title} {description} {location}".lower()
    return any(w in text for w in ["remote", "work from home", "anywhere", "worldwide"])


def make_job_key(job: Dict) -> str:
    return f"{job.get('company', '').lower()}|{job.get('title', '').lower()}|{job.get('url', '')}"
