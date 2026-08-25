import asyncio
from typing import List, Dict

from ..config import load_config
from .remote.remoteok import RemoteOKScraper
from .remote.remotive import RemotiveScraper
from .remote.yc_was import YCWASScraper
from .remote.wellfound import WellfoundScraper
from .remote.startup_jobs import StartupJobsScraper
from .bangladesh.linkedin_bd import LinkedInBDScraper
from .bangladesh.facebook_groups import FacebookGroupsScraper
from .bangladesh.bdtechjobs import BDTechJobsScraper


class JobAggregator:
    def __init__(self, config: dict = None):
        if config is None:
            config = load_config()
        self.config = config
        self.remote_scrapers = []
        self.bd_scrapers = []

        remote = config.get("search", {}).get("remote", {})
        if remote.get("remoteok"):
            self.remote_scrapers.append(RemoteOKScraper())
        if remote.get("remotive"):
            self.remote_scrapers.append(RemotiveScraper())
        if remote.get("yc_was"):
            self.remote_scrapers.append(YCWASScraper(config))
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

    async def search_remote(self, keywords: List[str]) -> List[Dict]:
        print(f"  Searching {len(self.remote_scrapers)} remote sources...")
        tasks = [s.search(keywords) for s in self.remote_scrapers]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_jobs = []
        for i, result in enumerate(results):
            if isinstance(result, list):
                all_jobs.extend(result)
                print(f"    {self.remote_scrapers[i].__class__.__name__}: {len(result)} jobs")
            elif isinstance(result, Exception):
                print(f"    {self.remote_scrapers[i].__class__.__name__}: ERROR - {result}")
        return all_jobs

    async def search_bangladesh(self, keywords: List[str]) -> List[Dict]:
        print(f"  Searching {len(self.bd_scrapers)} Bangladesh sources...")
        tasks = [s.search(keywords) for s in self.bd_scrapers]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_jobs = []
        for i, result in enumerate(results):
            if isinstance(result, list):
                all_jobs.extend(result)
                print(f"    {self.bd_scrapers[i].__class__.__name__}: {len(result)} jobs")
            elif isinstance(result, Exception):
                print(f"    {self.bd_scrapers[i].__class__.__name__}: ERROR - {result}")
        return all_jobs

    async def search_all(self, keywords: List[str]) -> List[Dict]:
        remote_jobs = await self.search_remote(keywords)
        bd_jobs = await self.search_bangladesh(keywords)
        return remote_jobs + bd_jobs
