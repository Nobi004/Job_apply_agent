import asyncio
from typing import List, Dict

from ..config import load_config
from .remote.remoteok import RemoteOKScraper
from .remote.remotive import RemotiveScraper
from .remote.yc_was import YCWASScraper
from .remote.wellfound import WellfoundScraper
from .remote.startup_jobs import StartupJobsScraper


class JobAggregator:
    def __init__(self, config: dict = None):
        if config is None:
            config = load_config()
        self.config = config
        self.scrapers = []

        remote = config.get("search", {}).get("remote", {})
        if remote.get("remoteok"):
            self.scrapers.append(RemoteOKScraper())
        if remote.get("remotive"):
            self.scrapers.append(RemotiveScraper())
        if remote.get("yc_was"):
            self.scrapers.append(YCWASScraper())
        if remote.get("wellfound"):
            self.scrapers.append(WellfoundScraper())
        if remote.get("startup_jobs"):
            self.scrapers.append(StartupJobsScraper())

    async def search_remote(self, keywords: List[str]) -> List[Dict]:
        print(f"  Searching {len(self.scrapers)} remote sources...")
        tasks = [scraper.search(keywords) for scraper in self.scrapers]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_jobs = []
        for i, result in enumerate(results):
            if isinstance(result, list):
                all_jobs.extend(result)
                print(f"    {self.scrapers[i].__class__.__name__}: {len(result)} jobs")
            elif isinstance(result, Exception):
                print(f"    {self.scrapers[i].__class__.__name__}: ERROR - {result}")

        return all_jobs
