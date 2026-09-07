"""B1: Unit tests for all 8 job source adapters.

Each adapter is tested with mocked HTTP responses to verify parsing logic.
"""
import os
import json
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-testing-only-32chars!")


# ── Fixtures ────────────────────────────────────────────────────────────

REMOTEOK_RESPONSE = [
    {"_meta": "metadata"},
    {
        "id": 1,
        "position": "Senior Python Developer",
        "company": "Acme Corp",
        "location": "Remote",
        "description": "Python, FastAPI",
        "salary_min": 80000,
        "salary_max": 120000,
        "tags": ["python", "fastapi"],
        "date": "2026-01-01",
    },
    {
        "id": 2,
        "position": "Frontend Engineer",
        "company": "WebCo",
        "location": "Remote",
        "description": "React, TypeScript",
        "tags": ["react"],
        "date": "2026-01-02",
    },
]

REMOTIVE_RESPONSE = {
    "jobs": [
        {
            "title": "Backend Engineer",
            "company_name": "TechStart",
            "candidate_required_location": "Anywhere",
            "url": "https://remotive.com/job/1",
            "description": "Django, Python",
            "salary": "$70k-$100k",
            "tags": [{"name": "python"}, {"name": "django"}],
            "publication_date": "2026-01-01",
        },
        {
            "title": "Data Scientist",
            "company_name": "DataCo",
            "candidate_required_location": "Remote",
            "url": "https://remotive.com/job/2",
            "description": "Python, ML",
            "tags": [{"name": "python"}],
            "publication_date": "2026-01-02",
        },
    ]
}

WELLFOUND_HTML = """
<html><body>
<div data-test="StartupResult">
  <a href="/jobs/123"><h2>ML Engineer</h2></a>
  <span data-test="StartupResultStartupName">AI Startup</span>
</div>
<div data-test="StartupResult">
  <a href="/jobs/456"><h2>DevOps Engineer</h2></a>
  <span data-test="StartupResultStartupName">CloudCo</span>
</div>
</body></html>
"""

STARTUP_JOBS_HTML = """
<html><body>
<div class="posting">
  <h2><a href="/job/1">Full Stack Dev</a></h2>
  <span class="company">StartupXYZ</span>
</div>
<div class="job-listing">
  <h2><a href="/job/2">Python Dev</a></h2>
  <span class="employer">PyStartup</span>
</div>
</body></html>
"""

LINKEDIN_BD_HTML = """
<html><body>
<div class="base-card">
  <h3 class="base-search-card__title">Software Engineer</h3>
  <h4 class="base-search-card__subtitle">BD Tech Ltd</h4>
  <span class="job-search-card__location">Dhaka, Bangladesh</span>
  <a href="https://linkedin.com/jobs/1?ref=123">Link</a>
</div>
<div class="base-card">
  <h3 class="base-search-card__title">ML Engineer</h3>
  <h4 class="base-search-card__subtitle">AI BD</h4>
  <span class="job-search-card__location">Bangladesh</span>
  <a href="https://linkedin.com/jobs/2">Link</a>
</div>
</body></html>
"""

BDTECHJOBS_HTML = """
<html><body>
<article class="job-card">
  <h2><a href="/jobs/1">Python Developer</a></h2>
  <span class="company">BD Tech Corp</span>
</article>
<div class="job-listing">
  <h3><a href="/jobs/2">React Developer</a></h3>
  <span class="employer">Web BD</span>
</div>
</body></html>
"""


# ── RemoteOK ─────────────────────────────────────────────────────────────

class TestRemoteOKScraper:
    def test_search_filters_by_keyword(self):
        from src.search.remote.remoteok import RemoteOKScraper
        scraper = RemoteOKScraper()
        scraper._fetch_json = AsyncMock(return_value=REMOTEOK_RESPONSE)

        import asyncio
        results = asyncio.run(scraper.search(["python"]))

        assert len(results) >= 1
        assert any("Python" in j["title"] for j in results)

    def test_normalize_job_fields(self):
        from src.search.remote.remoteok import RemoteOKScraper
        scraper = RemoteOKScraper()
        scraper._fetch_json = AsyncMock(return_value=REMOTEOK_RESPONSE)

        import asyncio
        results = asyncio.run(scraper.search(["python"]))

        job = results[0]
        assert "title" in job
        assert "company" in job
        assert "url" in job
        assert job["source"] == "RemoteOKScraper"
        assert job["remote"] is True

    def test_empty_response(self):
        from src.search.remote.remoteok import RemoteOKScraper
        scraper = RemoteOKScraper()
        scraper._fetch_json = AsyncMock(return_value=[{"_meta": "meta"}])

        import asyncio
        results = asyncio.run(scraper.search(["python"]))

        assert results == []


# ── Remotive ─────────────────────────────────────────────────────────────

class TestRemotiveScraper:
    def test_search_returns_jobs(self):
        from src.search.remote.remotive import RemotiveScraper
        scraper = RemotiveScraper()
        scraper._fetch_json = AsyncMock(return_value=REMOTIVE_RESPONSE)

        import asyncio
        results = asyncio.run(scraper.search(["python"]))

        assert len(results) == 2
        assert results[0]["title"] == "Backend Engineer"

    def test_deduplicates_across_keywords(self):
        from src.search.remote.remotive import RemotiveScraper
        scraper = RemotiveScraper()
        scraper._fetch_json = AsyncMock(return_value=REMOTIVE_RESPONSE)

        import asyncio
        results = asyncio.run(scraper.search(["python", "django"]))

        urls = [j["url"] for j in results]
        assert len(urls) == len(set(urls))

    def test_normalize_job_fields(self):
        from src.search.remote.remotive import RemotiveScraper
        scraper = RemotiveScraper()
        scraper._fetch_json = AsyncMock(return_value=REMOTIVE_RESPONSE)

        import asyncio
        results = asyncio.run(scraper.search(["python"]))

        job = results[0]
        assert job["source"] == "RemotiveScraper"
        assert job["remote"] is True
        assert "python" in [t.lower() for t in job.get("tags", [])]


# ── Wellfound ────────────────────────────────────────────────────────────

class TestWellfoundScraper:
    def test_search_parses_html(self):
        from src.search.remote.wellfound import WellfoundScraper
        scraper = WellfoundScraper()
        scraper._fetch = AsyncMock(return_value=WELLFOUND_HTML)

        import asyncio
        results = asyncio.run(scraper.search(["engineer"]))

        assert len(results) >= 1
        assert any("ML Engineer" in j["title"] for j in results)

    def test_normalize_job_fields(self):
        from src.search.remote.wellfound import WellfoundScraper
        scraper = WellfoundScraper()
        scraper._fetch = AsyncMock(return_value=WELLFOUND_HTML)

        import asyncio
        results = asyncio.run(scraper.search(["engineer"]))

        job = results[0]
        assert job["source"] == "WellfoundScraper"
        assert job["remote"] is True
        assert job["location"] == "Remote"


# ── StartupJobs ──────────────────────────────────────────────────────────

class TestStartupJobsScraper:
    def test_search_parses_html(self):
        from src.search.remote.startup_jobs import StartupJobsScraper
        scraper = StartupJobsScraper()
        scraper._fetch = AsyncMock(return_value=STARTUP_JOBS_HTML)

        import asyncio
        results = asyncio.run(scraper.search(["python"]))

        assert len(results) >= 1

    def test_normalize_job_fields(self):
        from src.search.remote.startup_jobs import StartupJobsScraper
        scraper = StartupJobsScraper()
        scraper._fetch = AsyncMock(return_value=STARTUP_JOBS_HTML)

        import asyncio
        results = asyncio.run(scraper.search(["dev"]))

        job = results[0]
        assert job["source"] == "StartupJobsScraper"
        assert job["remote"] is True


# ── YCWAS (Apify) ────────────────────────────────────────────────────────

class TestYCWASScraper:
    def test_skips_when_no_apify_token(self):
        from src.search.remote.yc_was import YCWASScraper
        scraper = YCWASScraper()

        with patch.dict(os.environ, {"APIFY_TOKEN": ""}, clear=False):
            import asyncio
            results = asyncio.run(scraper.search(["python"]))

        assert results == []

    def test_uses_apify_when_token_set(self):
        from src.search.remote.yc_was import YCWASScraper
        scraper = YCWASScraper()

        mock_client = MagicMock()
        mock_actor = MagicMock()
        mock_run = {"defaultDatasetId": "dataset123"}
        mock_actor.call.return_value = mock_run
        mock_client.actor.return_value = mock_actor

        mock_dataset = MagicMock()
        mock_dataset.iterate_items.return_value = [
            {"title": "YC Startup Dev", "company": "YCEntity", "url": "https://yc.com/1"}
        ]
        mock_client.dataset.return_value = mock_dataset

        with patch.dict(os.environ, {"APIFY_TOKEN": "test_token_123"}, clear=False):
            with patch("apify_client.ApifyClient", return_value=mock_client):
                import asyncio
                results = asyncio.run(scraper.search(["python"]))

        assert len(results) >= 1
        assert results[0]["source"] == "YCWASScraper"


# ── LinkedIn BD ──────────────────────────────────────────────────────────

class TestLinkedInBDScraper:
    def test_search_parses_html(self):
        from src.search.bangladesh.linkedin_bd import LinkedInBDScraper
        scraper = LinkedInBDScraper()
        scraper._fetch = AsyncMock(return_value=LINKEDIN_BD_HTML)

        import asyncio
        results = asyncio.run(scraper.search(["software"]))

        assert len(results) >= 1
        assert any("Software Engineer" in j["title"] for j in results)

    def test_rate_limit_delay(self):
        from src.search.bangladesh.linkedin_bd import LinkedInBDScraper
        scraper = LinkedInBDScraper()
        assert scraper.rate_limit_delay == 4.0

    def test_normalize_job_fields(self):
        from src.search.bangladesh.linkedin_bd import LinkedInBDScraper
        scraper = LinkedInBDScraper()
        scraper._fetch = AsyncMock(return_value=LINKEDIN_BD_HTML)

        import asyncio
        results = asyncio.run(scraper.search(["software"]))

        job = results[0]
        assert job["source"] == "LinkedInBDScraper"
        assert job["remote"] is False
        assert "Dhaka" in job["location"] or "Bangladesh" in job["location"]


# ── Facebook Groups ──────────────────────────────────────────────────────

class TestFacebookGroupsScraper:
    def test_skips_when_playwright_not_installed(self):
        from src.search.bangladesh.facebook_groups import FacebookGroupsScraper
        scraper = FacebookGroupsScraper(cookie_file="/nonexistent.json")

        with patch("src.search.bangladesh.facebook_groups.Path") as mock_path:
            mock_path.return_value.exists.return_value = False
            import asyncio
            results = asyncio.run(scraper.search(["python"]))

        assert results == []

    def test_rate_limit_delay(self):
        from src.search.bangladesh.facebook_groups import FacebookGroupsScraper
        scraper = FacebookGroupsScraper()
        assert scraper.rate_limit_delay == 3.0

    def test_default_groups_defined(self):
        from src.search.bangladesh.facebook_groups import FacebookGroupsScraper
        scraper = FacebookGroupsScraper()
        assert len(scraper.groups) > 0
        assert all("facebook.com" in g for g in scraper.groups)


# ── BDTechJobs ───────────────────────────────────────────────────────────

class TestBDTechJobsScraper:
    def test_search_parses_html(self):
        from src.search.bangladesh.bdtechjobs import BDTechJobsScraper
        scraper = BDTechJobsScraper()
        scraper._fetch = AsyncMock(return_value=BDTECHJOBS_HTML)

        import asyncio
        results = asyncio.run(scraper.search(["python"]))

        assert len(results) >= 1
        assert any("Python" in j["title"] for j in results)

    def test_normalize_job_fields(self):
        from src.search.bangladesh.bdtechjobs import BDTechJobsScraper
        scraper = BDTechJobsScraper()
        scraper._fetch = AsyncMock(return_value=BDTECHJOBS_HTML)

        import asyncio
        results = asyncio.run(scraper.search(["python"]))

        job = results[0]
        assert job["source"] == "BDTechJobsScraper"
        assert job["remote"] is False
        assert job["location"] == "Bangladesh"


# ── Aggregator ───────────────────────────────────────────────────────────

class TestJobAggregator:
    def test_config_drives_scraper_selection(self):
        from src.search.aggregator import JobAggregator
        config = {
            "search": {
                "remote": {"remoteok": True, "remotive": False, "yc_was": False, "wellfound": False, "startup_jobs": False},
                "bangladesh": {"linkedin": False, "facebook_groups": False, "bdtechjobs": False},
            }
        }
        agg = JobAggregator(config)
        assert len(agg.remote_scrapers) == 1
        assert len(agg.bd_scrapers) == 0

    def test_health_tracking(self):
        from src.search.aggregator import JobAggregator
        config = {
            "search": {
                "remote": {"remoteok": True, "remotive": False, "yc_was": False, "wellfound": False, "startup_jobs": False},
                "bangladesh": {"linkedin": False, "facebook_groups": False, "bdtechjobs": False},
            }
        }
        agg = JobAggregator(config)

        mock_scraper = MagicMock()
        mock_scraper.rate_limit_delay = 0
        mock_scraper.search = AsyncMock(return_value=[])
        agg.remote_scrapers = [mock_scraper]

        import asyncio
        asyncio.run(agg.search_remote(["python"]))

        health = agg.get_health()
        assert len(health) == 1
        assert list(health.values())[0]["status"] == "ok"
