import os
from typing import List, Dict

from ..base import BaseScraper


class YCWASScraper(BaseScraper):
    ACTOR_ID = "nomad-agent/ycombinator-was-scraper"

    def __init__(self, config=None):
        self.config = config or {}

    async def search(self, keywords: List[str]) -> List[Dict]:
        token = os.getenv("APIFY_TOKEN", "")
        if not token and self.config:
            token = self.config.get("apify", {}).get("token", "")
        if not token:
            print("  [YC WAS] APIFY_TOKEN not set, skipping")
            return []

        from apify_client import ApifyClient

        client = ApifyClient(token)
        results = []

        for keyword in keywords:
            try:
                run = client.actor(self.ACTOR_ID).call(run_input={
                    "queries": [keyword],
                    "remoteOnly": True,
                    "maxItems": 50,
                })
                for item in client.dataset(run["defaultDatasetId"]).iterate_items():
                    results.append(self.normalize_job({
                        "title": item.get("title"),
                        "company": item.get("company"),
                        "location": item.get("location", "Remote"),
                        "url": item.get("url"),
                        "description": item.get("description", ""),
                        "tags": item.get("tags", []),
                        "remote": True,
                    }))
            except Exception as e:
                print(f"  [YC WAS] Error searching '{keyword}': {e}")

        return results
