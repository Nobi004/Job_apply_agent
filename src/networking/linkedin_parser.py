"""LinkedIn Profile Parser — extract contact info from LinkedIn URLs.

Parses public LinkedIn profile data when the user provides a URL.
Uses basic HTTP requests to extract publicly available information.
"""

import logging
import re
from dataclasses import dataclass
from typing import Optional

import aiohttp

from ..search.user_agents import get_random_ua

logger = logging.getLogger(__name__)


@dataclass
class LinkedInProfile:
    """Parsed LinkedIn profile data."""

    name: str = ""
    headline: str = ""
    company: str = ""
    role: str = ""
    location: str = ""
    profile_url: str = ""
    about: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "headline": self.headline,
            "company": self.company,
            "role": self.role,
            "location": self.location,
            "profile_url": self.profile_url,
            "about": self.about,
        }


class LinkedInParser:
    """Parse LinkedIn profile information from URLs."""

    # Common headline patterns
    HEADLINE_PATTERNS = [
        # "Role at Company"
        r"^(.+?)\s+at\s+(.+)$",
        # "Role | Company"
        r"^(.+?)\s*\|\s*(.+)$",
        # "Role - Company"
        r"^(.+?)\s*-\s*(.+)$",
    ]

    ROLE_KEYWORDS = [
        "recruiter",
        "talent",
        "hiring",
        "engineering manager",
        "director",
        "vp",
        "head of",
        "lead",
        "senior",
        "staff",
        "principal",
        "software engineer",
        "data scientist",
        "machine learning",
        "ai engineer",
        "product manager",
    ]

    def parse_url(self, url: str) -> Optional[LinkedInProfile]:
        """
        Extract profile info from a LinkedIn URL.

        This parses the URL structure to extract what we can.
        For full profile data, the user needs to provide it manually.
        """
        if not url or "linkedin.com" not in url:
            return None

        profile = LinkedInProfile(profile_url=url)

        # Extract public identifier from URL
        # Patterns: linkedin.com/in/username, linkedin.com/in/username/detail
        match = re.search(r"linkedin\.com/in/([a-zA-Z0-9_-]+)", url)
        if match:
            identifier = match.group(1)
            # Use identifier as a hint for the name
            profile.name = identifier.replace("-", " ").replace("_", " ").title()

        return profile

    def parse_headline(self, headline: str) -> LinkedInProfile:
        """
        Parse a LinkedIn headline into role and company.

        Examples:
            "Senior AI Engineer at Google" → role="Senior AI Engineer", company="Google"
            "Recruiter | Meta" → role="Recruiter", company="Meta"
        """
        profile = LinkedInProfile(headline=headline)

        for pattern in self.HEADLINE_PATTERNS:
            match = re.match(pattern, headline, re.IGNORECASE)
            if match:
                raw_role = match.group(1).strip()
                raw_company = match.group(2).strip()

                profile.role = raw_role
                profile.company = raw_company
                break

        if not profile.role:
            # Fallback: use entire headline as role
            profile.role = headline

        return profile

    def infer_contact_type(self, profile: LinkedInProfile) -> str:
        """Infer contact type from headline/role."""
        combined = f"{profile.role} {profile.headline}".lower()

        if any(kw in combined for kw in ["recruiter", "talent", "hiring", "recruiting"]):
            return "recruiter"
        if any(kw in combined for kw in ["engineering manager", "director", "vp", "head of", "cto"]):
            return "hiring_manager"
        if any(kw in combined for kw in ["engineer", "developer", "scientist", "architect"]):
            return "engineer"

        return "recruiter"  # Default assumption

    async def fetch_profile(self, url: str) -> Optional[LinkedInProfile]:
        """
        Attempt to fetch profile data from LinkedIn.

        Note: LinkedIn blocks most automated requests.
        This is best-effort and may fail. Manual input is more reliable.
        """
        profile = self.parse_url(url)
        if not profile:
            return None

        try:
            headers = {"User-Agent": get_random_ua()}
            timeout = aiohttp.ClientTimeout(total=15)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, headers=headers) as response:
                    if response.status == 200:
                        html = await response.text()
                        return self._parse_html(html, profile)
        except Exception as e:
            logger.debug(f"Could not fetch LinkedIn profile: {e}")

        return profile

    def _parse_html(self, html: str, profile: LinkedInProfile) -> LinkedInProfile:
        """Extract profile data from LinkedIn HTML."""
        # Extract title tag
        title_match = re.search(r"<title>(.*?)</title>", html)
        if title_match:
            title = title_match.group(1)
            # LinkedIn title format: "Name - Headline | LinkedIn"
            parts = title.split(" - ")
            if len(parts) >= 2:
                profile.name = parts[0].strip()
                headline_part = parts[1].split("|")[0].strip()
                parsed = self.parse_headline(headline_part)
                profile.role = parsed.role
                profile.company = parsed.company

        return profile
