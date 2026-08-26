"""Base scraper with aiohttp, retry, rate limiting, and UA rotation."""
import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Optional

import aiohttp

from .user_agents import get_random_ua

logger = logging.getLogger(__name__)

# Default delays per source (seconds)
DEFAULT_DELAYS = {
    "LinkedInBDScraper": 4.0,
    "FacebookGroupsScraper": 3.0,
    "WellfoundScraper": 2.0,
    "default": 1.0,
}


class BaseScraper(ABC):
    """Base scraper with built-in resilience."""

    # Subclasses can override for stricter rate limits
    rate_limit_delay: float = 0
    max_retries: int = 3
    retry_base_delay: float = 1.0

    def __init__(self):
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create an aiohttp session."""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=30)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session

    async def close(self):
        """Close the aiohttp session."""
        if self._session and not self._session.closed:
            await self._session.close()

    def _get_headers(self) -> Dict[str, str]:
        """Get request headers with rotating User-Agent."""
        return {
            "User-Agent": get_random_ua(),
            "Accept": "application/json, text/html, */*",
            "Accept-Language": "en-US,en;q=0.9",
        }

    async def _fetch(
        self,
        url: str,
        params: Optional[Dict] = None,
        headers: Optional[Dict] = None,
    ) -> Optional[str]:
        """
        Fetch a URL with retry and exponential backoff.

        Returns response text or None on failure.
        """
        session = await self._get_session()
        request_headers = {**self._get_headers(), **(headers or {})}

        for attempt in range(self.max_retries):
            try:
                async with session.get(
                    url, headers=request_headers, params=params
                ) as response:
                    if response.status == 200:
                        return await response.text()
                    if response.status == 429:
                        retry_after = float(
                            response.headers.get("Retry-After", "10")
                        )
                        logger.warning(
                            f"Rate limited on {url}, waiting {retry_after}s"
                        )
                        await asyncio.sleep(retry_after)
                        continue
                    if response.status >= 500:
                        delay = self.retry_base_delay * (2 ** attempt)
                        logger.warning(
                            f"Server error {response.status} on {url}, "
                            f"retry {attempt+1}/{self.max_retries} in {delay}s"
                        )
                        await asyncio.sleep(delay)
                        continue
                    logger.warning(
                        f"HTTP {response.status} on {url}"
                    )
                    return None
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                delay = self.retry_base_delay * (2 ** attempt)
                logger.warning(
                    f"Request error on {url}: {e}, "
                    f"retry {attempt+1}/{self.max_retries} in {delay}s"
                )
                await asyncio.sleep(delay)

        logger.error(f"Failed to fetch {url} after {self.max_retries} retries")
        return None

    async def _fetch_json(
        self,
        url: str,
        params: Optional[Dict] = None,
        headers: Optional[Dict] = None,
    ) -> Optional[Dict | List]:
        """Fetch and parse JSON response."""
        text = await self._fetch(url, params=params, headers=headers)
        if text is None:
            return None
        try:
            import json
            return json.loads(text)
        except (json.JSONDecodeError, ValueError) as e:
            logger.error(f"JSON parse error from {url}: {e}")
            return None

    def normalize_job(self, raw_job: Dict) -> Dict:
        """Standardize a raw scraped job dict."""
        return {
            "title": raw_job.get("title", ""),
            "company": raw_job.get("company", ""),
            "location": raw_job.get("location", ""),
            "url": raw_job.get("url", ""),
            "source": self.__class__.__name__,
            "description": raw_job.get("description", ""),
            "salary": raw_job.get("salary", ""),
            "remote": raw_job.get("remote", True),
            "tags": raw_job.get("tags", []),
            "posted_at": raw_job.get("posted_at", None),
        }

    @abstractmethod
    async def search(self, keywords: List[str]) -> List[Dict]:
        """Search for jobs matching keywords."""
        pass
