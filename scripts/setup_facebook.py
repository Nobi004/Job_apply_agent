#!/usr/bin/env python3
"""
Setup Facebook authentication for scraping.
1. Browser opens -> log in manually
2. Press Enter in terminal
3. Session saved to data/facebook_auth.json
"""
import json
import asyncio
from pathlib import Path

AUTH_PATH = Path(__file__).parent.parent / "data" / "facebook_auth.json"


async def setup_facebook():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        await page.goto("https://www.facebook.com")
        print("\n1. Log in to Facebook manually in the browser window.")
        print("2. Press Enter here when done.\n")
        input()

        cookies = await context.cookies()
        AUTH_PATH.parent.mkdir(exist_ok=True)

        with open(AUTH_PATH, "w", encoding="utf-8") as f:
            json.dump({"cookies": cookies}, f)

        print(f"Auth saved to {AUTH_PATH}")
        await browser.close()


if __name__ == "__main__":
    asyncio.run(setup_facebook())
