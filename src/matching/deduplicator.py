from typing import List, Dict

from ..tracker.database import get_applied_urls
from ..utils.helpers import make_job_key


def deduplicate(jobs: List[Dict]) -> List[Dict]:
    seen = set()
    unique = []
    for job in jobs:
        key = make_job_key(job)
        if key not in seen:
            seen.add(key)
            unique.append(job)
    return unique


def filter_applied(jobs: List[Dict]) -> List[Dict]:
    applied = get_applied_urls()
    return [j for j in jobs if j.get("url") not in applied]
