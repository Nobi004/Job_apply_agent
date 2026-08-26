"""Tests for ATS Adapters."""
import pytest
from src.apply.ats.types import ATSType
from src.apply.ats.base import FormField, FormSchema
from src.apply.ats.greenhouse import GreenhouseAdapter
from src.apply.ats.lever import LeverAdapter
from src.apply.ats.factory import get_adapter, get_supported_types


# Sample Greenhouse HTML
GREENHOUSE_HTML = """
<div class="application-form">
  <form>
    <label for="first_name">First Name</label>
    <input type="text" name="first_name" id="first_name" required>

    <label for="last_name">Last Name</label>
    <input type="text" name="last_name" id="last_name" required>

    <label for="email">Email</label>
    <input type="email" name="email" id="email" required>

    <label for="phone">Phone</label>
    <input type="tel" name="phone" id="phone">

    <label for="resume">Resume</label>
    <input type="file" name="resume" id="resume" required>

    <label for="cover_letter">Cover Letter</label>
    <input type="file" name="cover_letter" id="cover_letter">

    <label for="linkedin">LinkedIn Profile</label>
    <input type="url" name="linkedin" id="linkedin">

    <select name="work_authorization" id="work_authorization">
      <option value="">Select...</option>
      <option value="us_citizen">US Citizen</option>
      <option value="green_card">Green Card</option>
      <option value="requires_sponsorship">Requires Sponsorship</option>
    </select>

    <label for="years_experience">Years of Experience</label>
    <input type="number" name="years_experience" id="years_experience">

    <textarea name="additional_info" id="additional_info"></textarea>
  </form>
</div>
"""

# Sample Lever HTML
LEVER_HTML = """
<div class="postings-wrapper">
  <form class="application-form" data-qa="application-form">
    <div class="field">
      <label data-qa="name-label">Full Name</label>
      <input name="name" data-qa="name-input" type="text" required>
    </div>
    <div class="field">
      <label data-qa="email-label">Email Address</label>
      <input name="email" data-qa="email-input" type="email" required>
    </div>
    <div class="field">
      <label data-qa="phone-label">Phone Number</label>
      <input name="phone" data-qa="phone-input" type="tel">
    </div>
    <div class="field">
      <label data-qa="resume-label">Resume</label>
      <input type="file" name="resume" data-qa="resume-upload" required>
    </div>
    <div class="field">
      <select name="experience_level" data-qa="experience-select">
        <option value="">Select level</option>
        <option value="junior">Junior</option>
        <option value="mid">Mid-Level</option>
        <option value="senior">Senior</option>
      </select>
    </div>
    <textarea name="cover_letter" data-qa="cover-letter-textarea"></textarea>
  </form>
</div>
"""


class TestGreenhouseAdapter:
    def test_parses_input_fields(self):
        adapter = GreenhouseAdapter()
        schema = adapter.get_form_fields(GREENHOUSE_HTML)

        assert isinstance(schema, FormSchema)
        assert schema.ats_type == "greenhouse"
        assert schema.field_count > 0

    def test_extracts_required_fields(self):
        adapter = GreenhouseAdapter()
        schema = adapter.get_form_fields(GREENHOUSE_HTML)

        required = [f for f in schema.fields if f.required]
        assert len(required) >= 3  # first_name, last_name, email, resume

    def test_extracts_file_upload(self):
        adapter = GreenhouseAdapter()
        schema = adapter.get_form_fields(GREENHOUSE_HTML)

        file_fields = [f for f in schema.fields if f.field_type == "file"]
        assert len(file_fields) >= 1

    def test_extracts_select_field(self):
        adapter = GreenhouseAdapter()
        schema = adapter.get_form_fields(GREENHOUSE_HTML)

        select_fields = [f for f in schema.fields if f.field_type == "select"]
        assert len(select_fields) >= 1

    def test_categorizes_fields(self):
        adapter = GreenhouseAdapter()
        schema = adapter.get_form_fields(GREENHOUSE_HTML)

        categories = {f.category for f in schema.fields}
        assert "personal" in categories

    def test_to_dict(self):
        adapter = GreenhouseAdapter()
        schema = adapter.get_form_fields(GREENHOUSE_HTML)

        d = schema.to_dict()
        assert "fields" in d
        assert "field_count" in d
        assert d["ats_type"] == "greenhouse"


class TestLeverAdapter:
    def test_parses_input_fields(self):
        adapter = LeverAdapter()
        schema = adapter.get_form_fields(LEVER_HTML)

        assert isinstance(schema, FormSchema)
        assert schema.ats_type == "lever"
        assert schema.field_count > 0

    def test_extracts_required_fields(self):
        adapter = LeverAdapter()
        schema = adapter.get_form_fields(LEVER_HTML)

        required = [f for f in schema.fields if f.required]
        assert len(required) >= 2  # name, email, resume

    def test_extracts_file_upload(self):
        adapter = LeverAdapter()
        schema = adapter.get_form_fields(LEVER_HTML)

        file_fields = [f for f in schema.fields if f.field_type == "file"]
        assert len(file_fields) >= 1

    def test_categorizes_fields(self):
        adapter = LeverAdapter()
        schema = adapter.get_form_fields(LEVER_HTML)

        categories = {f.category for f in schema.fields}
        assert "personal" in categories


class TestFactory:
    def test_get_greenhouse_adapter(self):
        adapter = get_adapter(ATSType.GREENHOUSE)
        assert isinstance(adapter, GreenhouseAdapter)

    def test_get_lever_adapter(self):
        adapter = get_adapter(ATSType.LEVER)
        assert isinstance(adapter, LeverAdapter)

    def test_get_unsupported_adapter(self):
        adapter = get_adapter(ATSType.SUCCESSFACTORS)
        assert adapter is None

    def test_supported_types(self):
        types = get_supported_types()
        assert ATSType.GREENHOUSE in types
        assert ATSType.LEVER in types
