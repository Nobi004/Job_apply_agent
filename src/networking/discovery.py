"""Contact Discovery — find contacts at target companies.

Combines multiple signals to identify potential contacts:
- LinkedIn profile parsing
- Job description extraction
- Company website parsing
- Manual input
"""

import logging
import re
from dataclasses import dataclass
from typing import List, Optional

from .linkedin_parser import LinkedInParser

logger = logging.getLogger(__name__)


@dataclass
class DiscoveredContact:
    """A discovered potential contact."""

    name: str
    role: str
    company: str
    email: str = ""
    linkedin_url: str = ""
    confidence: float = 0.0
    source: str = ""
    notes: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "role": self.role,
            "company": self.company,
            "email": self.email,
            "linkedin_url": self.linkedin_url,
            "confidence": self.confidence,
            "source": self.source,
            "notes": self.notes,
        }


class ContactDiscovery:
    """Discover contacts at target companies."""

    EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
    LINKEDIN_PATTERN = re.compile(r"linkedin\.com/in/[a-zA-Z0-9_-]+")

    def __init__(self):
        self.parser = LinkedInParser()

    def discover_from_job_description(
        self,
        job_description: str,
        company_name: str,
    ) -> List[DiscoveredContact]:
        """
        Extract contact signals from a job description.

        Looks for:
        - Email addresses
        - LinkedIn profile URLs
        - Contact person names
        """
        contacts = []

        # Extract emails
        emails = self.EMAIL_PATTERN.findall(job_description)
        for email in emails:
            contacts.append(
                DiscoveredContact(
                    name="",
                    role="recruiter",
                    company=company_name,
                    email=email,
                    confidence=0.6,
                    source="job_description",
                    notes="Found in job description",
                )
            )

        # Extract LinkedIn URLs
        linkedin_urls = self.LINKEDIN_PATTERN.findall(job_description)
        for url in linkedin_urls:
            full_url = f"https://www.{url}" if not url.startswith("http") else url
            profile = self.parser.parse_url(full_url)
            if profile:
                contacts.append(
                    DiscoveredContact(
                        name=profile.name,
                        role=self.parser.infer_contact_type(profile),
                        company=company_name,
                        linkedin_url=full_url,
                        confidence=0.7,
                        source="job_description",
                        notes="LinkedIn profile found in job description",
                    )
                )

        # Look for contact person patterns
        # "Contact: John Smith" or "Reach out to john@company.com"
        contact_patterns = [
            r"[Cc]ontact:\s*([A-Z][a-z]+\s+[A-Z][a-z]+)",
            r"[Rr]each out to\s+([A-Z][a-z]+\s+[A-Z][a-z]+)",
            r"[Ff]or questions?,?\s*contact\s+([A-Z][a-z]+\s+[A-Z][a-z]+)",
        ]
        for pattern in contact_patterns:
            match = re.search(pattern, job_description)
            if match:
                contacts.append(
                    DiscoveredContact(
                        name=match.group(1),
                        role="recruiter",
                        company=company_name,
                        confidence=0.5,
                        source="job_description",
                        notes="Contact person mentioned in job description",
                    )
                )

        return contacts

    def discover_from_linkedin(self, linkedin_url: str) -> Optional[DiscoveredContact]:
        """
        Create a contact from a LinkedIn URL.

        This is synchronous — uses URL parsing only.
        For full profile data, use fetch_profile().
        """
        profile = self.parser.parse_url(linkedin_url)
        if not profile:
            return None

        return DiscoveredContact(
            name=profile.name,
            role=self.parser.infer_contact_type(profile),
            company=profile.company or "",
            linkedin_url=linkedin_url,
            confidence=0.8,
            source="linkedin",
            notes="Manually provided LinkedIn URL",
        )

    def parse_bulk_contacts(
        self,
        text: str,
        default_company: str = "",
    ) -> List[DiscoveredContact]:
        """
        Parse multiple contacts from free-form text.

        Supports formats:
        - "Name, Role, Company"
        - "Name - Role at Company"
        - Email addresses
        - LinkedIn URLs
        """
        contacts = []

        # Split by lines or commas
        lines = re.split(r"[,;\n]", text)

        for line in lines:
            line = line.strip()
            if not line or len(line) < 3:
                continue

            # Check if it's a LinkedIn URL
            if "linkedin.com" in line:
                contact = self.discover_from_linkedin(line)
                if contact:
                    contacts.append(contact)
                continue

            # Check if it's an email
            email_match = self.EMAIL_PATTERN.search(line)
            if email_match:
                contacts.append(
                    DiscoveredContact(
                        name="",
                        role="recruiter",
                        company=default_company,
                        email=email_match.group(),
                        confidence=0.5,
                        source="manual",
                    )
                )
                continue

            # Try to parse "Name, Role, Company" or "Name - Role at Company"
            parts = re.split(r"[-,|]", line)
            if len(parts) >= 2:
                name = parts[0].strip()
                role_company = parts[1].strip()

                # Try to extract role and company
                role_match = re.match(r"(.+?)\s+at\s+(.+)", role_company, re.IGNORECASE)
                if role_match:
                    role = role_match.group(1).strip()
                    company = role_match.group(2).strip()
                else:
                    role = role_company
                    company = parts[2].strip() if len(parts) > 2 else default_company

                if len(name.split()) >= 2:  # At least first + last name
                    contacts.append(
                        DiscoveredContact(
                            name=name,
                            role=role,
                            company=company,
                            confidence=0.6,
                            source="manual",
                        )
                    )

        return contacts
