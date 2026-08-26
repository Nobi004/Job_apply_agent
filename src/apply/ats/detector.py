"""ATS Detector — identify which ATS a job URL uses.

Combines URL pattern matching with HTML signature detection
to classify job posting URLs into their ATS platform.
"""
import re
from typing import Optional
from urllib.parse import urlparse

from .types import ATSType


# URL domain patterns → ATS type
URL_PATTERNS = {
    ATSType.GREENHOUSE: [
        r"boards\.greenhouse\.io",
        r"jobs\.greenhouse\.io",
    ],
    ATSType.LEVER: [
        r"jobs\.lever\.co",
        r"jobs\.leap\.co",
    ],
    ATSType.ASHBY: [
        r"jobs\.ashbyhq\.com",
        r"ashbyhq\.com",
    ],
    ATSType.WORKDAY: [
        r"myworkdayjobs\.com",
        r"workday\.com",
    ],
    ATSType.SMARTRECRUITERS: [
        r"smartrecruiters\.com",
    ],
    ATSType.ICIMS: [
        r"icims\.com",
    ],
    ATSType.SUCCESSFACTORS: [
        r"successfactors\.(com|sf)",
    ],
    ATSType.LINKEDIN: [
        r"linkedin\.com/jobs",
        r"linkedin\.com/work",
    ],
}

# HTML content signatures → ATS type (checked in page source)
HTML_SIGNATURES = {
    ATSType.GREENHOUSE: [
        "greenhouse",
        "gh-card",
        "board-container",
    ],
    ATSType.LEVER: [
        "lever-",
        "postings-container",
        "application-form",
    ],
    ATSType.ASHBY: [
        "ashby",
        "ashby-org",
        "job-posting",
    ],
    ATSType.WORKDAY: [
        "workday",
        "wf-application",
    ],
    ATSType.SMARTRECRUITERS: [
        "smartrecruiters",
        "sr-",
    ],
    ATSType.ICIMS: [
        "icims",
    ],
    ATSType.SUCCESSFACTORS: [
        "successfactors",
        "sap-successfactors",
    ],
    ATSType.LINKEDIN: [
        "linkedin",
        "job-details",
    ],
}


class ATSDetector:
    """Detects which ATS a job URL belongs to."""

    def detect_from_url(self, url: str) -> tuple:
        """
        Detect ATS type from URL pattern.

        Args:
            url: The job posting URL.

        Returns:
            (ATSType, confidence) tuple.
            Confidence is 0.0-1.0.
        """
        if not url:
            return ATSType.UNKNOWN, 0.0

        parsed = urlparse(url)
        domain = parsed.netloc.lower() + parsed.path.lower()

        for ats_type, patterns in URL_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, domain):
                    return ats_type, 1.0

        return ATSType.UNKNOWN, 0.0

    def detect_from_html(self, html: str) -> tuple:
        """
        Detect ATS type from page HTML content.

        Args:
            html: The page HTML source.

        Returns:
            (ATSType, confidence) tuple.
        """
        if not html:
            return ATSType.UNKNOWN, 0.0

        html_lower = html.lower()
        scores = {}

        for ats_type, signatures in HTML_SIGNATURES.items():
            matches = sum(
                1 for sig in signatures if sig in html_lower
            )
            if matches > 0:
                scores[ats_type] = matches / len(signatures)

        if not scores:
            return ATSType.UNKNOWN, 0.0

        best_type = max(scores, key=scores.get)
        confidence = min(1.0, scores[best_type])
        return best_type, confidence

    def detect(
        self, url: str, html: Optional[str] = None
    ) -> tuple:
        """
        Detect ATS using URL + optional HTML.

        If both methods agree, confidence is high.
        If they disagree, HTML wins (more reliable).
        If only URL is available, use URL alone.

        Returns:
            (ATSType, confidence) tuple.
        """
        url_type, url_conf = self.detect_from_url(url)

        if html:
            html_type, html_conf = detect_from_html(html)
            if html_type != ATSType.UNKNOWN:
                if html_type == url_type:
                    return html_type, 1.0
                return html_type, html_conf

        return url_type, url_conf


def detect_from_html(html: str) -> tuple:
    """Standalone function for HTML-based detection."""
    detector = ATSDetector()
    return detector.detect_from_html(html)
