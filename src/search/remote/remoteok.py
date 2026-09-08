"""RemoteOK scraper — async aiohttp with retry."""

import logging
from typing import Dict, List

from ..base import BaseScraper

logger = logging.getLogger(__name__)


class RemoteOKScraper(BaseScraper):
    BASE_URL = "https://remoteok.com/api"

    async def search(self, keywords: List[str]) -> List[Dict]:
        data = await self._fetch_json(self.BASE_URL)
        if not data or not isinstance(data, list):
            return []

        # First element is metadata
        jobs = data[1:] if len(data) > 1 else []
        results = []

        for job in jobs:
            position = job.get("position", "").lower()
            if any(kw.lower() in position for kw in keywords):
                results.append(
                    self.normalize_job(
                        {
                            "title": job.get("position"),
                            "company": job.get("company"),
                            "location": job.get("location", "Remote"),
                            "url": f"https://remoteok.com/remote-jobs/{job.get('id')}",
                            "description": job.get("description", ""),
                            "salary": f"${job.get('salary_min', 'N/A')}-${job.get('salary_max', 'N/A')}",
                            "tags": job.get("tags", []),
                            "posted_at": job.get("date"),
                            "remote": True,
                        }
                    )
                )
        return results
