from abc import ABC, abstractmethod
from typing import List, Dict


class BaseScraper(ABC):
    @abstractmethod
    async def search(self, keywords: List[str]) -> List[Dict]:
        pass

    def normalize_job(self, raw_job: Dict) -> Dict:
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
