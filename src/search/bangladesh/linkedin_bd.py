import requests
from typing import List, Dict
from bs4 import BeautifulSoup
import time

from ..base import BaseScraper


class LinkedInBDScraper(BaseScraper):
    SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    JOB_URL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/"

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
                        job_url = link["href"].split("?")[0] if link else ""
                        description = ""

                        if job_url:
                            description = self._fetch_description(job_url, headers)

                        results.append(self.normalize_job({
                            "title": title_el.text.strip(),
                            "company": company_el.text.strip() if company_el else "",
                            "location": location_el.text.strip() if location_el else "Bangladesh",
                            "url": job_url,
                            "description": description,
                            "remote": False,
                        }))
            except Exception as e:
                print(f"  [LinkedIn BD] Error searching '{keyword}': {e}")

        return results

    def _fetch_description(self, job_url: str, headers: dict) -> str:
        try:
            time.sleep(1)
            resp = requests.get(job_url, headers=headers, timeout=10)
            if resp.status_code != 200:
                return ""
            soup = BeautifulSoup(resp.text, "html.parser")
            desc_el = soup.select_one(".description__text")
            if desc_el:
                return desc_el.get_text(strip=True, separator=" ")[:2000]
            desc_el = soup.select_one(".show-more-less-html__markup")
            if desc_el:
                return desc_el.get_text(strip=True, separator=" ")[:2000]
        except Exception:
            pass
        return ""
