"""Playwright-based ATS Form Filler.

Uses Playwright to automate browser-based form filling for ATS platforms.
Falls back to dict-based filling when Playwright is not installed.
"""

import asyncio
import logging
from typing import Any, Dict, Optional

from src.apply.ats.base import FormSchema

logger = logging.getLogger(__name__)

_PLAYWRIGHT_AVAILABLE = False
try:
    from playwright.async_api import Browser, Page, async_playwright

    _PLAYWRIGHT_AVAILABLE = True
except ImportError:
    pass


class FormFiller:
    """Automates filling of ATS application forms via browser or dict-based mapping."""

    def __init__(self, headless: bool = True):
        self.headless = headless
        self._browser: Optional[Browser] = None
        self._playwright: Any = None

    async def start(self) -> None:
        if not _PLAYWRIGHT_AVAILABLE:
            logger.info("Playwright not installed — using dict-based form filling")
            return
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.headless)

    async def stop(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def fill_form(
        self,
        form_url: str,
        answers: Dict[str, Any],
        schema: Optional[FormSchema] = None,
    ) -> Dict[str, Any]:
        """Fill an online form or return a mapping dict.

        If Playwright is available, navigates to form_url and fills fields.
        Otherwise returns a dict mapping field names to values.

        Returns:
            Dict with keys: method ("browser"|"dict"), filled (count), fields (list)
        """
        if self._browser:
            return await self._fill_browser(form_url, answers, schema)
        return self._fill_dict(answers, schema)

    async def _fill_browser(
        self,
        form_url: str,
        answers: Dict[str, Any],
        schema: Optional[FormSchema] = None,
    ) -> Dict[str, Any]:
        page: Page = await self._browser.new_page()  # type: ignore[union-attr]
        filled_fields = []
        try:
            await page.goto(form_url, wait_until="domcontentloaded", timeout=30000)
            for field_name, value in answers.items():
                if value is None or value == "":
                    continue
                try:
                    await self._fill_field(page, field_name, value)
                    filled_fields.append(field_name)
                except Exception as e:
                    logger.warning("Could not fill field %s: %s", field_name, e)
        except Exception as e:
            logger.error("Failed to load form %s: %s", form_url, e)
        finally:
            await page.close()

        return {"method": "browser", "filled": len(filled_fields), "fields": filled_fields}

    async def _fill_field(self, page: "Page", field_name: str, value: Any) -> None:
        selectors = [
            f'[name="{field_name}"]',
            f'[id="{field_name}"]',
            f'[data-automation-id="{field_name}"]',
            f'[data-qa="{field_name}"]',
        ]
        for sel in selectors:
            el = await page.query_selector(sel)
            if el:
                tag = await el.evaluate("e => e.tagName")
                input_type = await el.evaluate("e => e.type") if tag == "INPUT" else ""

                if tag == "SELECT":
                    await el.select_option(str(value))
                elif tag == "TEXTAREA" or tag == "INPUT":
                    if input_type == "checkbox":
                        if value:
                            await el.check()
                    elif input_type == "file":
                        await el.set_input_files(str(value))
                    else:
                        await el.fill(str(value))
                return
        logger.debug("Field %s not found on page", field_name)

    def _fill_dict(
        self,
        answers: Dict[str, Any],
        schema: Optional[FormSchema] = None,
    ) -> Dict[str, Any]:
        filled = []
        for field_name, value in answers.items():
            if value is not None and value != "":
                filled.append(field_name)
        return {"method": "dict", "filled": len(filled), "fields": filled}


def fill_form_sync(
    form_url: str,
    answers: Dict[str, Any],
    schema: Optional[FormSchema] = None,
    headless: bool = True,
) -> Dict[str, Any]:
    """Synchronous wrapper for FormFiller.fill_form."""
    filler = FormFiller(headless=headless)

    async def _run():
        await filler.start()
        try:
            return await filler.fill_form(form_url, answers, schema)
        finally:
            await filler.stop()

    return asyncio.run(_run())
