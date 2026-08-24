import requests
from typing import List, Dict

from ..base import BaseScraper


class RemotiveScraper(BaseScraper):
    BASE_URL = "https://remotive.com/api/remote-jobs"

    async def search(self, keywords: List[str]) -> List[Dict]:
        results = []
        seen_urls = set()

        for keyword in keywords:
            response = requests.get(
                self.BASE_URL,
                params={"search": keyword, "limit": 100},
                timeout=15,
            )
            response.raise_for_status()
            jobs = response.json().get("jobs", [])

            for job in jobs:
                url = job.get("url", "")
                if url in seen_urls:
                    continue
                seen_urls.add(url)

                results.append(self.normalize_job({
                    "title": job.get("title"),
                    "company": job.get("company_name"),
                    "location": job.get("candidate_required_location", "Remote"),
                    "url": url,
                    "description": job.get("description", ""),
                    "salary": job.get("salary", ""),
                    "tags": job.get("tags", []),
                    "posted_at": job.get("publication_date"),
                    "remote": True,
                }))
        return results
