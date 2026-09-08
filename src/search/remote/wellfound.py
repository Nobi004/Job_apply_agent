"""Wellfound (AngelList) scraper — async aiohttp with retry."""

import logging
from typing import Dict, List

from bs4 import BeautifulSoup

from ..base import BaseScraper

logger = logging.getLogger(__name__)


class WellfoundScraper(BaseScraper):
    BASE_URL = "https://wellfound.com/role/r/remote"

    async def search(self, keywords: List[str]) -> List[Dict]:
        results = []

        for keyword in keywords:
            url = f"{self.BASE_URL}/{keyword.replace(' ', '-')}"
            html = await self._fetch(url)
            if not html:
                continue

            soup = BeautifulSoup(html, "html.parser")
            cards = soup.select('[data-test="StartupResult"]')

            for card in cards:
                title_el = card.select_one("h2, [data-test='StartupResultTitle']")
                company_el = card.select_one("[data-test='StartupResultStartupName']")
                link_el = card.select_one("a[href]")

                if not title_el or not link_el:
                    continue

                title = title_el.get_text(strip=True)
                company = company_el.get_text(strip=True) if company_el else ""
                href = link_el.get("href", "")

                if href and not str(href).startswith("http"):
                    href = f"https://wellfound.com{href}"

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
