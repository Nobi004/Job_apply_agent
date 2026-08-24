import requests
from typing import List, Dict

from ..base import BaseScraper


class RemoteOKScraper(BaseScraper):
    BASE_URL = "https://remoteok.com/api"

    async def search(self, keywords: List[str]) -> List[Dict]:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        response = requests.get(self.BASE_URL, headers=headers, timeout=15)
        response.raise_for_status()
        jobs = response.json()[1:]

        results = []
        for job in jobs:
            position = job.get("position", "").lower()
            if any(kw.lower() in position for kw in keywords):
                results.append(self.normalize_job({
                    "title": job.get("position"),
                    "company": job.get("company"),
                    "location": job.get("location", "Remote"),
                    "url": f"https://remoteok.com/remote-jobs/{job.get('id')}",
                    "description": job.get("description", ""),
                    "salary": f"${job.get('salary_min', 'N/A')}-${job.get('salary_max', 'N/A')}",
                    "tags": job.get("tags", []),
                    "posted_at": job.get("date"),
                    "remote": True,
                }))
        return results
