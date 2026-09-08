"""StartupJobs scraper — async aiohttp with retry."""

import logging
from typing import Dict, List

from bs4 import BeautifulSoup

from ..base import BaseScraper

logger = logging.getLogger(__name__)


class StartupJobsScraper(BaseScraper):
    BASE_URL = "https://startup.jobs/search"

    async def search(self, keywords: List[str]) -> List[Dict]:
        results = []

        for keyword in keywords:
            html = await self._fetch(self.BASE_URL, params={"q": keyword})
            if not html:
                continue

            soup = BeautifulSoup(html, "html.parser")
            listings = soup.select(".job-listing, .posting")

            for listing in listings:
                title_el = listing.select_one("h2, .posting-title, a")
                if not title_el:
                    continue

                link_el = listing.select_one("a[href]")
                title = title_el.get_text(strip=True)
                href = link_el.get("href", "") if link_el else ""

                if href and not str(href).startswith("http"):
                    href = f"https://startup.jobs{href}"

                company_el = listing.select_one(".posting-company, .company")
                company = company_el.get_text(strip=True) if company_el else ""

                results.append(
                    self.normalize_job(
                        {
                            "title": title,
                            "company": company,
                            "location": "Remote",
                            "url": href,
                            "remote": True,
                        }
                    )
                )

        return results
