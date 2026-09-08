"""BDTechJobs scraper — async aiohttp with retry."""

import logging
from typing import Dict, List

from bs4 import BeautifulSoup

from ..base import BaseScraper

logger = logging.getLogger(__name__)


class BDTechJobsScraper(BaseScraper):
    BASE_URL = "https://bdtechjobs.com/jobs"

    async def search(self, keywords: List[str]) -> List[Dict]:
        html = await self._fetch(self.BASE_URL)
        if not html:
            return []

        soup = BeautifulSoup(html, "html.parser")
        listings = soup.select(".job-listing, .job-card, article")

        results = []
        for listing in listings:
            title_el = listing.select_one("h2, h3, .job-title, a")
            if not title_el:
                continue

            title = title_el.get_text(strip=True)
            if not any(kw.lower() in title.lower() for kw in keywords):
                continue

            link_el = listing.select_one("a[href]")
            href = link_el.get("href", "") if link_el else ""
            if href and not str(href).startswith("http"):
                href = f"https://bdtechjobs.com{href}"

            company_el = listing.select_one(".company, .employer")
            company = company_el.get_text(strip=True) if company_el else ""

            results.append(
                self.normalize_job(
                    {
                        "title": title,
                        "company": company,
                        "location": "Bangladesh",
                        "url": href,
                        "remote": False,
                    }
                )
            )

        return results
