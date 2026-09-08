"""Job aggregator with inter-source delays and scraper health tracking."""

import asyncio
import logging
from typing import Dict, List

from ..config import load_config
from .bangladesh.bdtechjobs import BDTechJobsScraper
from .bangladesh.facebook_groups import FacebookGroupsScraper
from .bangladesh.linkedin_bd import LinkedInBDScraper
from .remote.remoteok import RemoteOKScraper
from .remote.remotive import RemotiveScraper
from .remote.startup_jobs import StartupJobsScraper
from .remote.wellfound import WellfoundScraper
from .remote.yc_was import YCWASScraper

logger = logging.getLogger(__name__)


class JobAggregator:
    def __init__(self, config: dict = None):
        if config is None:
            config = load_config()
        self.config = config
        self.remote_scrapers = []
        self.bd_scrapers = []
        self.health: Dict[str, Dict] = {}

        remote = config.get("search", {}).get("remote", {})
        if remote.get("remoteok"):
            self.remote_scrapers.append(RemoteOKScraper())
        if remote.get("remotive"):
            self.remote_scrapers.append(RemotiveScraper())
        if remote.get("yc_was"):
            self.remote_scrapers.append(YCWASScraper())
        if remote.get("wellfound"):
            self.remote_scrapers.append(WellfoundScraper())
        if remote.get("startup_jobs"):
            self.remote_scrapers.append(StartupJobsScraper())

        bd = config.get("search", {}).get("bangladesh", {})
        if bd.get("linkedin"):
            self.bd_scrapers.append(LinkedInBDScraper())
        if bd.get("facebook_groups"):
            self.bd_scrapers.append(FacebookGroupsScraper())
        if bd.get("bdtechjobs"):
            self.bd_scrapers.append(BDTechJobsScraper())

    async def _run_scraper(self, scraper, keywords: List[str]) -> List[Dict]:
        """Run a single scraper with rate limiting and error tracking."""
        name = scraper.__class__.__name__
        try:
            # Apply source-specific delay before request
            if scraper.rate_limit_delay > 0:
                await asyncio.sleep(scraper.rate_limit_delay)

            jobs = await scraper.search(keywords)
            self.health[name] = {
                "status": "ok",
                "jobs_found": len(jobs),
                "error": None,
            }
            return jobs
        except Exception as e:
            logger.error(f"{name} failed: {e}")
            self.health[name] = {
                "status": "error",
                "jobs_found": 0,
                "error": str(e),
            }
            return []

    async def search_remote(self, keywords: List[str]) -> List[Dict]:
        """Search all remote sources sequentially with delays."""
        logger.info(f"Searching {len(self.remote_scrapers)} remote sources...")
        all_jobs = []

        for scraper in self.remote_scrapers:
            jobs = await self._run_scraper(scraper, keywords)
            all_jobs.extend(jobs)
            name = scraper.__class__.__name__
            logger.info(f"  {name}: {len(jobs)} jobs")

        return all_jobs

    async def search_bangladesh(self, keywords: List[str]) -> List[Dict]:
        """Search all Bangladesh sources sequentially with delays."""
        logger.info(f"Searching {len(self.bd_scrapers)} Bangladesh sources...")
        all_jobs = []

        for scraper in self.bd_scrapers:
            jobs = await self._run_scraper(scraper, keywords)
            all_jobs.extend(jobs)
            name = scraper.__class__.__name__
            logger.info(f"  {name}: {len(jobs)} jobs")

        return all_jobs

    async def search_all(self, keywords: List[str]) -> List[Dict]:
        """Search all sources and return combined results."""
        remote_jobs = await self.search_remote(keywords)
        bd_jobs = await self.search_bangladesh(keywords)
        return remote_jobs + bd_jobs

    async def close(self):
        """Close all scraper sessions."""
        all_scrapers = self.remote_scrapers + self.bd_scrapers
        for scraper in all_scrapers:
            await scraper.close()

    def get_health(self) -> Dict[str, Dict]:
        """Return scraper health status from last run."""
        return self.health
