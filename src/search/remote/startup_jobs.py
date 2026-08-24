import requests
from typing import List, Dict
from bs4 import BeautifulSoup

from ..base import BaseScraper


class StartupJobsScraper(BaseScraper):
    BASE_URL = "https://startup.jobs"

    async def search(self, keywords: List[str]) -> List[Dict]:
        results = []
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

        for keyword in keywords:
            try:
                response = requests.get(
                    f"{self.BASE_URL}/search?q={keyword}",
                    headers=headers,
                    timeout=15,
                )
                if response.status_code != 200:
                    continue

                soup = BeautifulSoup(response.text, "html.parser")

                for listing in soup.select(".job-listing, .posting"):
                    title_el = listing.select_one("h3, .posting-title, .job-title")
                    company_el = listing.select_one(".company-name, .posting-company")
                    link = listing.find("a", href=True)

                    if title_el:
                        results.append(self.normalize_job({
                            "title": title_el.text.strip(),
                            "company": company_el.text.strip() if company_el else "",
                            "location": "Remote",
                            "url": f"{self.BASE_URL}{link['href']}" if link else "",
                            "remote": True,
                        }))
            except Exception as e:
                print(f"  [StartupJobs] Error searching '{keyword}': {e}")

        return results
