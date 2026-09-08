"""Facebook Groups scraper — async with Playwright."""

import asyncio
import json
import logging
import os
from typing import Dict, List, Optional

from ..base import BaseScraper

logger = logging.getLogger(__name__)

DEFAULT_GROUPS = [
    "https://www.facebook.com/groups/BangladeshTechJobs",
    "https://www.facebook.com/groups/DhakaTechJobs",
    "https://www.facebook.com/groups/BangladeshAICareers",
]


class FacebookGroupsScraper(BaseScraper):
    rate_limit_delay = 3.0

    def __init__(self, cookie_file: Optional[str] = None):
        super().__init__()
        self.cookie_file = cookie_file or "data/facebook_auth.json"
        self.groups = DEFAULT_GROUPS

    async def search(self, keywords: List[str]) -> List[Dict]:
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            logger.warning("Playwright not installed, skipping Facebook scraper")
            return []

        if not os.path.exists(self.cookie_file):
            logger.warning(f"Facebook auth file not found: {self.cookie_file}")
            return []

        results = []
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context()

                # Load cookies
                with open(self.cookie_file) as f:
                    cookies = json.load(f)
                await context.add_cookies(cookies)

                page = await context.new_page()

                for group_url in self.groups:
                    try:
                        await page.goto(group_url, wait_until="networkidle")
                        await asyncio.sleep(3)

                        posts = await page.query_selector_all(
                            "[data-ad-rendering-role='comment_container'], .userContent, [role='article']"
                        )

                        for post in posts:
                            text = await post.inner_text()
                            text_lower = text.lower()

                            if any(kw.lower() in text_lower for kw in keywords):
                                link_el = await post.query_selector("a[href]")
                                href = ""
                                if link_el:
                                    href = await link_el.get_attribute("href") or ""

                                results.append(
                                    self.normalize_job(
                                        {
                                            "title": text[:100].strip(),
                                            "company": "Facebook Group",
                                            "location": "Bangladesh",
                                            "url": href or group_url,
                                            "description": text[:500],
                                            "remote": False,
                                        }
                                    )
                                )
                    except Exception as e:
                        logger.warning(f"Error scraping {group_url}: {e}")

                await browser.close()
        except Exception as e:
            logger.error(f"Facebook scraper error: {e}")

        return results
