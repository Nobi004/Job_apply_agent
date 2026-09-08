"""LinkedIn Bangladesh scraper — async aiohttp with aggressive rate limiting."""

import logging
from typing import Dict, List

from bs4 import BeautifulSoup

from ..base import BaseScraper

logger = logging.getLogger(__name__)


class LinkedInBDScraper(BaseScraper):
    BASE_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    rate_limit_delay = 4.0  # Aggressive — LinkedIn blocks fast

    async def search(self, keywords: List[str]) -> List[Dict]:
        results = []

        for keyword in keywords:
            params = {
                "keywords": keyword,
                "location": "Bangladesh",
                "sortBy": "DD",  # Sort by date
                "start": 0,
            }
            html = await self._fetch(self.BASE_URL, params=params)
            if not html:
                continue

            soup = BeautifulSoup(html, "html.parser")
            cards = soup.select(".base-card")

            for card in cards:
                title_el = card.select_one(".base-search-card__title")
                company_el = card.select_one(".base-search-card__subtitle")
                link_el = card.select_one("a[href]")

                if not title_el or not link_el:
                    continue

                title = title_el.get_text(strip=True)
                company = company_el.get_text(strip=True) if company_el else ""
                href = str(link_el.get("href", "")).split("?")[0]

                location_el = card.select_one(".job-search-card__location")
                location = location_el.get_text(strip=True) if location_el else "Bangladesh"

                results.append(
                    self.normalize_job(
                        {
                            "title": title,
                            "company": company,
                            "location": location,
                            "url": href,
                            "remote": False,
                        }
                    )
                )

        return results
