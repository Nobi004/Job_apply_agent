"""Tests for Sprint 6E: ATS Automation + Advanced Features.

Tests new ATS adapters, form filler, JD parser, salary intel, company research.
"""
import os

import pytest

os.environ.setdefault("LLM_PROVIDER", "ollama")
os.environ.setdefault("LLM_MODEL", "test-model")

from src.apply.ats.types import ATSType
from src.apply.ats.base import FormField, FormSchema
from src.apply.ats.ashby import AshbyAdapter
from src.apply.ats.workday import WorkdayAdapter
from src.apply.ats.smartrecruiters import SmartRecruitersAdapter
from src.apply.ats.icims import ICIMSAdapter
from src.apply.ats.factory import get_adapter, get_supported_types
from src.apply.form_filler import FormFiller, fill_form_sync
from src.ai.jd_parser import JobDescriptionParser, ParsedJobDescription, JobRequirement
from src.ai.salary_intel import SalaryIntelligence, SalaryEstimate
from src.ai.company_research import CompanyResearcher, CompanyProfile


def _browser_available() -> bool:
    # Skip browser tests where Playwright browsers were never downloaded (CI).
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            return os.path.exists(p.chromium.executable_path)
    except Exception:
        return False


requires_browser = pytest.mark.skipif(not _browser_available(), reason="Playwright browser not installed")


# ─────────────────────────────────────────────────────
# Sample HTML for new ATS platforms
# ─────────────────────────────────────────────────────

ASHBY_HTML = """
<div class="ashby-application-form">
  <form>
    <label for="firstName">First Name</label>
    <input type="text" name="firstName" id="firstName" required>
    <label for="lastName">Last Name</label>
    <input type="text" name="lastName" id="lastName" required>
    <label for="email">Email</label>
    <input type="email" name="email" id="email" required>
    <label for="phone">Phone</label>
    <input type="tel" name="phone" id="phone">
    <label for="resume">Resume</label>
    <input type="file" name="resume" id="resume" required>
    <label for="linkedinUrl">LinkedIn</label>
    <input type="url" name="linkedinUrl" id="linkedinUrl">
    <label for="yearsExperience">Years of Experience</label>
    <input type="number" name="yearsExperience" id="yearsExperience">
    <label for="coverLetter">Cover Letter</label>
    <textarea name="coverLetter" id="coverLetter"></textarea>
  </form>
</div>
"""

WORKDAY_HTML = """
<div class="wf-application">
  <form>
    <label for="applicant_legal_name">Full Legal Name</label>
    <input type="text" name="applicant_legal_name" id="applicant_legal_name" required>
    <label for="email_address">Email Address</label>
    <input type="email" name="email_address" id="email_address" aria-required="true">
    <label for="phone_number">Phone Number</label>
    <input type="tel" name="phone_number" id="phone_number">
    <label for="resume">Resume</label>
    <input type="file" name="resume" id="resume" required>
    <select name="work_authorization_us" id="work_authorization_us">
      <option value="">Select</option>
      <option value="us_citizen">US Citizen</option>
      <option value="requires_sponsorship">Requires Sponsorship</option>
    </select>
    <textarea name="additional_information" id="additional_information"></textarea>
  </form>
</div>
"""

SMARTRECRUITERS_HTML = """
<div class="sr-app">
  <form>
    <label for="firstName">First Name</label>
    <input type="text" name="firstName" data-test="firstName" required>
    <label for="email">Email</label>
    <input type="email" name="email" data-test="email" required>
    <label for="phone">Phone</label>
    <input type="tel" name="phone" data-test="phone">
    <label for="resume">Resume/CV</label>
    <input type="file" name="resume" data-test="resume" required>
    <select name="experienceLevel" data-test="experienceLevel">
      <option value="">Select</option>
      <option value="junior">Junior</option>
      <option value="mid">Mid-Level</option>
      <option value="senior">Senior</option>
    </select>
    <textarea name="coverLetter" data-test="coverLetter"></textarea>
  </form>
</div>
"""

ICIMS_HTML = """
<div class="icims-content">
  <form>
    <label for="iCIMS_First_Name">First Name</label>
    <input type="text" name="iCIMS_First_Name" id="iCIMS_First_Name" required>
    <label for="iCIMS_Last_Name">Last Name</label>
    <input type="text" name="iCIMS_Last_Name" id="iCIMS_Last_Name" required>
    <label for="iCIMS_Email">Email</label>
    <input type="email" name="iCIMS_Email" id="iCIMS_Email" required>
    <label for="iCIMS_Phone">Phone</label>
    <input type="tel" name="iCIMS_Phone" id="iCIMS_Phone">
    <label for="iCIMS_Resume">Resume</label>
    <input type="file" name="iCIMS_Resume" id="iCIMS_Resume" required>
    <select name="iCIMS_Work_Authorization" id="iCIMS_Work_Authorization">
      <option value="">Select</option>
      <option value="authorized">Authorized</option>
      <option value="not_authorized">Not Authorized</option>
    </select>
  </form>
</div>
"""

SAMPLE_JD = """
Senior Software Engineer — Remote

We are looking for a Senior Software Engineer to join our team.
Location: Remote (US)

Requirements:
- 5+ years of experience in Python or Java
- Strong experience with AWS, Docker, Kubernetes
- Experience with PostgreSQL and Redis
- Familiarity with React and Node.js
- Bachelor's degree in Computer Science or related field

Nice to have:
- Experience with machine learning and PyTorch
- Knowledge of TypeScript
- GraphQL experience

Salary: $150,000 - $200,000 USD

We offer visa sponsorship for qualified candidates.

Benefits:
- Health, dental, vision insurance
- 401(k) matching
- Unlimited PTO
- Remote work environment
"""


# ─────────────────────────────────────────────────────
# Ashby Adapter
# ─────────────────────────────────────────────────────

class TestAshbyAdapter:
    def test_parses_fields(self):
        adapter = AshbyAdapter()
        schema = adapter.get_form_fields(ASHBY_HTML)
        assert isinstance(schema, FormSchema)
        assert schema.ats_type == "ashby"
        assert schema.field_count >= 7

    def test_extracts_required(self):
        adapter = AshbyAdapter()
        schema = adapter.get_form_fields(ASHBY_HTML)
        required = [f for f in schema.fields if f.required]
        assert len(required) >= 3

    def test_extracts_file_upload(self):
        adapter = AshbyAdapter()
        schema = adapter.get_form_fields(ASHBY_HTML)
        files = [f for f in schema.fields if f.field_type == "file"]
        assert len(files) >= 1

    def test_categorizes_fields(self):
        adapter = AshbyAdapter()
        schema = adapter.get_form_fields(ASHBY_HTML)
        categories = {f.category for f in schema.fields}
        assert "personal" in categories


# ─────────────────────────────────────────────────────
# Workday Adapter
# ─────────────────────────────────────────────────────

class TestWorkdayAdapter:
    def test_parses_fields(self):
        adapter = WorkdayAdapter()
        schema = adapter.get_form_fields(WORKDAY_HTML)
        assert isinstance(schema, FormSchema)
        assert schema.ats_type == "workday"
        assert schema.field_count >= 6

    def test_extracts_required(self):
        adapter = WorkdayAdapter()
        schema = adapter.get_form_fields(WORKDAY_HTML)
        required = [f for f in schema.fields if f.required]
        assert len(required) >= 3  # name, email (aria-required), resume

    def test_extracts_select(self):
        adapter = WorkdayAdapter()
        schema = adapter.get_form_fields(WORKDAY_HTML)
        selects = [f for f in schema.fields if f.field_type == "select"]
        assert len(selects) >= 1


# ─────────────────────────────────────────────────────
# SmartRecruiters Adapter
# ─────────────────────────────────────────────────────

class TestSmartRecruitersAdapter:
    def test_parses_fields(self):
        adapter = SmartRecruitersAdapter()
        schema = adapter.get_form_fields(SMARTRECRUITERS_HTML)
        assert isinstance(schema, FormSchema)
        assert schema.ats_type == "smartrecruiters"
        assert schema.field_count >= 6

    def test_extracts_required(self):
        adapter = SmartRecruitersAdapter()
        schema = adapter.get_form_fields(SMARTRECRUITERS_HTML)
        required = [f for f in schema.fields if f.required]
        assert len(required) >= 2


# ─────────────────────────────────────────────────────
# iCIMS Adapter
# ─────────────────────────────────────────────────────

class TestICIMSAdapter:
    def test_parses_fields(self):
        adapter = ICIMSAdapter()
        schema = adapter.get_form_fields(ICIMS_HTML)
        assert isinstance(schema, FormSchema)
        assert schema.ats_type == "icims"
        assert schema.field_count >= 5

    def test_extracts_required(self):
        adapter = ICIMSAdapter()
        schema = adapter.get_form_fields(ICIMS_HTML)
        required = [f for f in schema.fields if f.required]
        assert len(required) >= 3


# ─────────────────────────────────────────────────────
# Factory
# ─────────────────────────────────────────────────────

class TestNewAdapterFactory:
    def test_get_ashby(self):
        adapter = get_adapter(ATSType.ASHBY)
        assert isinstance(adapter, AshbyAdapter)

    def test_get_workday(self):
        adapter = get_adapter(ATSType.WORKDAY)
        assert isinstance(adapter, WorkdayAdapter)

    def test_get_smartrecruiters(self):
        adapter = get_adapter(ATSType.SMARTRECRUITERS)
        assert isinstance(adapter, SmartRecruitersAdapter)

    def test_get_icims(self):
        adapter = get_adapter(ATSType.ICIMS)
        assert isinstance(adapter, ICIMSAdapter)

    def test_all_supported(self):
        types = get_supported_types()
        assert ATSType.GREENHOUSE in types
        assert ATSType.LEVER in types
        assert ATSType.ASHBY in types
        assert ATSType.WORKDAY in types
        assert ATSType.SMARTRECRUITERS in types
        assert ATSType.ICIMS in types

    def test_unsupported_returns_none(self):
        adapter = get_adapter(ATSType.SUCCESSFACTORS)
        assert adapter is None


# ─────────────────────────────────────────────────────
# Form Filler
# ─────────────────────────────────────────────────────

class TestFormFiller:
    def test_dict_filling(self):
        filler = FormFiller()
        answers = {"firstName": "John", "email": "john@test.com"}
        result = filler._fill_dict(answers)
        assert result["method"] == "dict"
        assert result["filled"] == 2

    def test_dict_filling_skips_empty(self):
        filler = FormFiller()
        answers = {"firstName": "John", "email": ""}
        result = filler._fill_dict(answers)
        assert result["filled"] == 1

    def test_dict_filling_with_schema(self):
        filler = FormFiller()
        schema = FormSchema(fields=[
            FormField(name="firstName", label="First Name", field_type="text", required=True),
            FormField(name="email", label="Email", field_type="email", required=True),
        ])
        answers = {"firstName": "John", "email": "john@test.com"}
        result = filler._fill_dict(answers, schema)
        assert result["filled"] == 2

    @requires_browser
    def test_sync_wrapper(self):
        result = fill_form_sync("http://example.com", {"name": "Test"}, headless=True)
        assert result["method"] in ("dict", "browser")
        assert result["filled"] == 1


# ─────────────────────────────────────────────────────
# Job Description Parser
# ─────────────────────────────────────────────────────

class TestJobDescriptionParser:
    def test_regex_parses_title(self):
        parser = JobDescriptionParser()
        result = parser.parse(SAMPLE_JD)
        assert result.title == "Senior Software Engineer — Remote"

    def test_regex_parses_location(self):
        parser = JobDescriptionParser()
        result = parser.parse(SAMPLE_JD)
        assert "remote" in result.location.lower()

    def test_regex_parses_remote(self):
        parser = JobDescriptionParser()
        result = parser.parse(SAMPLE_JD)
        assert result.remote is True

    def test_regex_parses_salary(self):
        parser = JobDescriptionParser()
        result = parser.parse(SAMPLE_JD)
        assert result.salary_min == 150000
        assert result.salary_max == 200000

    def test_regex_parses_experience(self):
        parser = JobDescriptionParser()
        result = parser.parse(SAMPLE_JD)
        assert result.experience_level == "senior"

    def test_regex_parses_employment_type(self):
        parser = JobDescriptionParser()
        result = parser.parse("Senior Software Engineer — Remote\nFull Time position")
        assert result.employment_type == "full_time"

    def test_regex_parses_skills(self):
        parser = JobDescriptionParser()
        result = parser.parse(SAMPLE_JD)
        assert len(result.skills) > 0
        assert "python" in result.skills

    def test_regex_parses_visa(self):
        parser = JobDescriptionParser()
        result = parser.parse(SAMPLE_JD)
        assert result.visa_sponsorship is True

    def test_source_is_fallback(self):
        parser = JobDescriptionParser()
        result = parser.parse(SAMPLE_JD)
        assert result.source == "fallback"

    def test_to_dict(self):
        parser = JobDescriptionParser()
        result = parser.parse(SAMPLE_JD)
        d = result.to_dict()
        assert "title" in d
        assert "skills" in d
        assert "source" in d

    def test_empty_jd(self):
        parser = JobDescriptionParser()
        result = parser.parse("")
        assert result.title == ""
        assert result.source == "fallback"

    def test_junior_level(self):
        parser = JobDescriptionParser()
        result = parser.parse("Junior Software Engineer at Acme Corp")
        assert result.experience_level == "junior"

    def test_no_visa_mention(self):
        parser = JobDescriptionParser()
        result = parser.parse("Software Engineer position")
        assert result.visa_sponsorship is None


# ─────────────────────────────────────────────────────
# Salary Intelligence
# ─────────────────────────────────────────────────────

class TestSalaryIntelligence:
    def test_estimate_senior_engineer(self):
        si = SalaryIntelligence()
        result = si.estimate("Senior Software Engineer", "San Francisco", "senior")
        assert result.salary_min is not None
        assert result.salary_max is not None
        assert result.salary_max > result.salary_min

    def test_estimate_junior(self):
        si = SalaryIntelligence()
        result = si.estimate("Junior Developer", "Austin", "junior")
        assert result.salary_min is not None
        assert result.salary_min < 120000

    def test_location_multiplier(self):
        si = SalaryIntelligence()
        sf = si.estimate("Software Engineer", "San Francisco", "mid")
        remote = si.estimate("Software Engineer", "Remote", "mid")
        assert sf.salary_min >= remote.salary_min

    def test_estimate_ml_engineer(self):
        si = SalaryIntelligence()
        result = si.estimate("ML Engineer", "New York", "senior")
        assert result.salary_min > 100000

    def test_fallback_source(self):
        si = SalaryIntelligence()
        result = si.estimate("Software Engineer", "", "mid")
        assert result.source == "fallback"

    def test_to_dict(self):
        si = SalaryIntelligence()
        result = si.estimate("Software Engineer", "", "mid")
        d = result.to_dict()
        assert "salary_min" in d
        assert "salary_max" in d
        assert "source" in d

    def test_compare_offers(self):
        si = SalaryIntelligence()
        offers = [
            SalaryEstimate(role="A", location="", experience_level="senior", salary_min=100000, salary_max=150000, median=125000),
            SalaryEstimate(role="B", location="", experience_level="senior", salary_min=120000, salary_max=180000, median=150000),
        ]
        ranked = si.compare_offers(offers)
        assert ranked[0].median >= ranked[1].median

    def test_unknown_role(self):
        si = SalaryIntelligence()
        result = si.estimate("Designer", "", "mid")
        assert result.salary_min is not None

    def test_fall_back_role_matching(self):
        si = SalaryIntelligence()
        result = si.estimate("Machine Learning Engineer", "", "mid")
        assert result.salary_min > 80000


# ─────────────────────────────────────────────────────
# Company Research
# ─────────────────────────────────────────────────────

class TestCompanyResearcher:
    def test_fallback_research(self):
        cr = CompanyResearcher()
        result = cr.research("Google")
        assert result.name == "Google"
        assert result.source == "fallback"

    def test_infer_tech_from_jd(self):
        cr = CompanyResearcher()
        result = cr.research("Acme", "Python and React developer with AWS")
        assert len(result.tech_stack) > 0

    def test_infer_culture(self):
        cr = CompanyResearcher()
        result = cr.research("Acme", "Fast-paced startup with work-life balance")
        assert "fast-paced" in result.culture_keywords

    def test_interview_prep(self):
        cr = CompanyResearcher()
        profile = cr.research("Acme", "Python developer")
        prep = cr.generate_interview_prep(profile, "Software Engineer")
        assert prep["company"] == "Acme"
        assert len(prep["questions_to_ask"]) > 0
        assert len(prep["research_points"]) > 0

    def test_to_dict(self):
        cr = CompanyResearcher()
        result = cr.research("TestCo")
        d = result.to_dict()
        assert "name" in d
        assert "tech_stack" in d
        assert "source" in d

    def test_empty_jd(self):
        cr = CompanyResearcher()
        result = cr.research("Acme")
        assert result.name == "Acme"
        assert len(result.interview_tips) > 0

    def test_visa_hint(self):
        cr = CompanyResearcher()
        result = cr.research("Acme", "We offer visa sponsorship for H1B")
        assert any("visa" in t.lower() for t in result.interview_tips)
