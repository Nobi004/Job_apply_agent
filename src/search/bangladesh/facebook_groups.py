import json
import asyncio
from pathlib import Path
from typing import List, Dict

from ..base import BaseScraper

AUTH_PATH = Path(__file__).parent.parent.parent.parent / "data" / "facebook_auth.json"


class FacebookGroupsScraper(BaseScraper):
    GROUPS = [
        "BDTechJobs",
        "BangladeshITProfessionals",
        "StartupJobsBangladesh",
    ]

    async def search(self, keywords: List[str]) -> List[Dict]:
        if not AUTH_PATH.exists():
            print("  [Facebook] Auth not found. Run setup_facebook.py first.")
            return []

        from playwright.async_api import async_playwright

        results = []
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context()

            with open(AUTH_PATH, encoding="utf-8") as f:
                auth_data = json.load(f)
            await context.add_cookies(auth_data.get("cookies", []))

            page = await context.new_page()

            for group in self.GROUPS:
                try:
                    await page.goto(
                        f"https://www.facebook.com/groups/{group}",
                        wait_until="networkidle",
                        timeout=20000,
                    )
                    await page.wait_for_timeout(3000)

                    posts = await page.query_selector_all(
                        "[data-ad-rendering-role='story_message'], [data-ad-preview='message']"
                    )

                    for post in posts[:20]:
                        text = await post.inner_text()
                        if any(kw.lower() in text.lower() for kw in keywords):
                            link_el = await post.query_selector("a[href*='posts'], a[href*='permalink']")
                            link = await link_el.get_attribute("href") if link_el else ""

                            results.append(self.normalize_job({
                                "title": text[:120].replace("\n", " "),
                                "company": f"Facebook Group: {group}",
                                "location": "Bangladesh",
                                "url": link,
                                "description": text,
                                "remote": False,
                            }))
                except Exception as e:
                    print(f"  [Facebook] Error scraping group '{group}': {e}")

            await browser.close()

        return results
