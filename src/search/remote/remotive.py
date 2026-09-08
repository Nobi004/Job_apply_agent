"""Remotive scraper — async aiohttp with retry."""

import logging
from typing import Dict, List

from ..base import BaseScraper

logger = logging.getLogger(__name__)


class RemotiveScraper(BaseScraper):
    BASE_URL = "https://remotive.com/api/remote-jobs"

    async def search(self, keywords: List[str]) -> List[Dict]:
        seen_urls = set()
        results = []

        for keyword in keywords:
            data = await self._fetch_json(self.BASE_URL, params={"search": keyword, "limit": 100})
            if not data or "jobs" not in data:
                continue

            for job in data["jobs"]:  # type: ignore[call-overload]
                url = job.get("url", "")
                if url in seen_urls:
                    continue
                seen_urls.add(url)

                title = job.get("title", "")
                company = job.get("company_name", "")
                tags = [t.get("name", "") for t in job.get("tags", [])]

                results.append(
                    self.normalize_job(
                        {
                            "title": title,
                            "company": company,
                            "location": job.get("candidate_required_location", ""),
                            "url": url,
                            "description": job.get("description", ""),
                            "salary": job.get("salary", ""),
                            "tags": tags,
                            "posted_at": job.get("publication_date"),
                            "remote": True,
                        }
                    )
                )

        return results
