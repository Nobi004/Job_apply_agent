"""Tests for ATS Detection."""
import pytest
from src.apply.ats.types import ATSType
from src.apply.ats.detector import ATSDetector, detect_from_html


@pytest.fixture
def detector():
    return ATSDetector()


class TestATSDetector:
    def test_detect_greenhouse_url(self, detector):
        url = "https://boards.greenhouse.io/techstartup/jobs/12345"
        ats_type, conf = detector.detect_from_url(url)
        assert ats_type == ATSType.GREENHOUSE
        assert conf == 1.0

    def test_detect_lever_url(self, detector):
        url = "https://jobs.lever.co/example/abc123"
        ats_type, conf = detector.detect_from_url(url)
        assert ats_type == ATSType.LEVER
        assert conf == 1.0

    def test_detect_ashby_url(self, detector):
        url = "https://jobs.ashbyhq.com/company/role/123"
        ats_type, conf = detector.detect_from_url(url)
        assert ats_type == ATSType.ASHBY
        assert conf == 1.0

    def test_detect_workday_url(self, detector):
        url = "https://company.wd5.myworkdayjobs.com/en-US/External"
        ats_type, conf = detector.detect_from_url(url)
        assert ats_type == ATSType.WORKDAY
        assert conf == 1.0

    def test_detect_linkedin_url(self, detector):
        url = "https://www.linkedin.com/jobs/view/12345"
        ats_type, conf = detector.detect_from_url(url)
        assert ats_type == ATSType.LINKEDIN
        assert conf == 1.0

    def test_detect_unknown_url(self, detector):
        url = "https://example.com/careers/123"
        ats_type, conf = detector.detect_from_url(url)
        assert ats_type == ATSType.UNKNOWN
        assert conf == 0.0

    def test_detect_empty_url(self, detector):
        ats_type, conf = detector.detect_from_url("")
        assert ats_type == ATSType.UNKNOWN

    def test_detect_greenhouse_html(self, detector):
        html = '<div class="gh-card">Job Title</div><script>greenhouse</script>'
        ats_type, conf = detector.detect_from_html(html)
        assert ats_type == ATSType.GREENHOUSE
        assert conf > 0

    def test_detect_lever_html(self, detector):
        html = '<div class="lever-posting">Job Title</div>'
        ats_type, conf = detector.detect_from_html(html)
        assert ats_type == ATSType.LEVER
        assert conf > 0

    def test_detect_unknown_html(self, detector):
        html = "<html><body>Just a regular page</body></html>"
        ats_type, conf = detector.detect_from_html(html)
        assert ats_type == ATSType.UNKNOWN

    def test_detect_empty_html(self, detector):
        ats_type, conf = detector.detect_from_html("")
        assert ats_type == ATSType.UNKNOWN

    def test_full_detect_url_only(self, detector):
        url = "https://boards.greenhouse.io/company/jobs/999"
        ats_type, conf = detector.detect(url)
        assert ats_type == ATSType.GREENHOUSE
        assert conf == 1.0

    def test_full_detect_url_and_html_agree(self, detector):
        url = "https://boards.greenhouse.io/company/jobs/999"
        html = '<div class="gh-card">Job</div>'
        ats_type, conf = detector.detect(url, html=html)
        assert ats_type == ATSType.GREENHOUSE
        assert conf == 1.0

    def test_full_detect_html_overrides_url(self, detector):
        # Generic URL but HTML reveals the ATS
        url = "https://example.com/careers/123"
        html = '<div class="lever-posting">Job</div>'
        ats_type, conf = detector.detect(url, html=html)
        assert ats_type == ATSType.LEVER
