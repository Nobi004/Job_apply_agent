import requests
from typing import List, Dict
from bs4 import BeautifulSoup

from ..base import BaseScraper


class BDTechJobsScraper(BaseScraper):
    BASE_URL = "https://bdtechjobs.com"

    async def search(self, keywords: List[str]) -> List[Dict]:
        results = []
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

        try:
            response = requests.get(f"{self.BASE_URL}/jobs", headers=headers, timeout=15)
            if response.status_code != 200:
                return results

            soup = BeautifulSoup(response.text, "html.parser")

            for listing in soup.select(".job-card, .job-item, article"):
                title_el = listing.select_one("h3, h2, .job-title, a")
                company_el = listing.select_one(".company, .company-name")
                link = listing.find("a", href=True)

                if title_el:
                    title = title_el.text.strip()
                    if any(kw.lower() in title.lower() for kw in keywords):
                        results.append(self.normalize_job({
                            "title": title,
                            "company": company_el.text.strip() if company_el else "",
                            "location": "Bangladesh",
                            "url": f"{self.BASE_URL}{link['href']}" if link and link.get("href", "").startswith("/") else (link["href"] if link else ""),
                            "remote": False,
                        }))
        except Exception as e:
            print(f"  [BDTechJobs] Error: {e}")

        return results
