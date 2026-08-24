import requests
from typing import List, Dict
from bs4 import BeautifulSoup

from ..base import BaseScraper


class WellfoundScraper(BaseScraper):
    BASE_URL = "https://wellfound.com/role"

    async def search(self, keywords: List[str]) -> List[Dict]:
        results = []
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

        for keyword in keywords:
            slug = keyword.lower().replace(" ", "-")
            url = f"{self.BASE_URL}/{slug}/remote"
            try:
                response = requests.get(url, headers=headers, timeout=15)
                if response.status_code != 200:
                    continue

                soup = BeautifulSoup(response.text, "html.parser")

                for listing in soup.select("[data-test='StartupResult'], .styles_component__Ey28k"):
                    title_el = listing.select_one("h2, [data-test='jobTitle']")
                    company_el = listing.select_one("[data-test='companyName'], .styles_companyName__jbGsC")

                    if title_el:
                        link = listing.find("a", href=True)
                        results.append(self.normalize_job({
                            "title": title_el.text.strip(),
                            "company": company_el.text.strip() if company_el else "",
                            "location": "Remote",
                            "url": f"https://wellfound.com{link['href']}" if link else "",
                            "remote": True,
                        }))
            except Exception as e:
                print(f"  [Wellfound] Error searching '{keyword}': {e}")

        return results
