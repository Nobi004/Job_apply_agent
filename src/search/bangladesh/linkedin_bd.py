import requests
from typing import List, Dict
from bs4 import BeautifulSoup

from ..base import BaseScraper


class LinkedInBDScraper(BaseScraper):
    SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"

    async def search(self, keywords: List[str]) -> List[Dict]:
        results = []
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

        for keyword in keywords:
            params = {
                "keywords": keyword,
                "location": "Bangladesh",
                "start": 0,
                "sortBy": "DD",
            }
            try:
                response = requests.get(
                    self.SEARCH_URL, params=params, headers=headers, timeout=15
                )
                if response.status_code != 200:
                    continue

                soup = BeautifulSoup(response.text, "html.parser")

                for card in soup.select(".base-card"):
                    title_el = card.select_one(".base-search-card__title")
                    company_el = card.select_one(".base-search-card__subtitle")
                    link = card.select_one("a", href=True)
                    location_el = card.select_one(".job-search-card__location")

                    if title_el:
                        results.append(self.normalize_job({
                            "title": title_el.text.strip(),
                            "company": company_el.text.strip() if company_el else "",
                            "location": location_el.text.strip() if location_el else "Bangladesh",
                            "url": link["href"].split("?")[0] if link else "",
                            "remote": False,
                        }))
            except Exception as e:
                print(f"  [LinkedIn BD] Error searching '{keyword}': {e}")

        return results
