"""Tests for Sprint 7F: DB Migration + New Models.

Tests UserUsage, OutreachTemplate, MarketSnapshot, SavedSearch models.
"""
import pytest

from src.models.base import Base
from src.models.usage import UserUsage, OutreachTemplate, MarketSnapshot, SavedSearch


class TestUserUsageModel:
    def test_create_usage(self):
        usage = UserUsage(user_id=1, feature="ats_scan")
        assert usage.user_id == 1
        assert usage.feature == "ats_scan"

    def test_usage_with_metadata(self):
        usage = UserUsage(user_id=1, feature="outreach", metadata_={"channel": "linkedin"})
        assert usage.metadata_ == {"channel": "linkedin"}

    def test_usage_table_name(self):
        assert UserUsage.__tablename__ == "user_usage"

    def test_usage_with_explicit_count(self):
        usage = UserUsage(user_id=1, feature="scan", count=5)
        assert usage.count == 5


class TestOutreachTemplateModel:
    def test_create_template(self):
        tpl = OutreachTemplate(
            user_id=1, name="Cold Email", channel="cold_email",
            body_template="Hi {{name}},",
        )
        assert tpl.name == "Cold Email"
        assert tpl.is_active is True
        assert tpl.use_count == 0

    def test_template_with_variables(self):
        tpl = OutreachTemplate(
            user_id=1, name="Custom", channel="linkedin_dm",
            body_template="Hello {{name}} from {{company}}",
            variables=["name", "company"],
        )
        assert len(tpl.variables) == 2

    def test_template_table_name(self):
        assert OutreachTemplate.__tablename__ == "outreach_templates"

    def test_template_with_all_fields(self):
        tpl = OutreachTemplate(
            user_id=1, name="Test", channel="follow_up",
            subject_template="Following up",
            body_template="Hi, following up...",
            tone="casual",
            variables=["name"],
            is_active=False,
            use_count=10,
        )
        assert tpl.tone == "casual"
        assert tpl.is_active is False
        assert tpl.use_count == 10


class TestMarketSnapshotModel:
    def test_create_snapshot(self):
        snap = MarketSnapshot(
            snapshot_date="2026-01-01",
            total_jobs=1000,
            top_skills=[{"skill": "python", "count": 500}],
        )
        assert snap.total_jobs == 1000
        assert len(snap.top_skills) == 1

    def test_snapshot_table_name(self):
        assert MarketSnapshot.__tablename__ == "market_snapshots"

    def test_snapshot_with_salary(self):
        snap = MarketSnapshot(
            snapshot_date="2026-01-01",
            total_jobs=500,
            avg_salary_min=150000,
            avg_salary_max=250000,
            remote_pct=60.0,
            visa_sponsorship_pct=40.0,
        )
        assert snap.avg_salary_min == 150000
        assert snap.remote_pct == 60.0


class TestSavedSearchModel:
    def test_create_search(self):
        search = SavedSearch(
            user_id=1, name="AI Engineer Remote",
            search_params={"keywords": ["python", "ai"], "remote": True},
        )
        assert search.name == "AI Engineer Remote"

    def test_search_with_alerts(self):
        search = SavedSearch(
            user_id=1, name="Weekly Alert",
            search_params={"keywords": ["ml"]},
            alert_enabled=True,
            alert_frequency="weekly",
        )
        assert search.alert_enabled is True
        assert search.alert_frequency == "weekly"

    def test_search_table_name(self):
        assert SavedSearch.__tablename__ == "saved_searches"

    def test_search_explicit_fields(self):
        search = SavedSearch(
            user_id=1, name="Test",
            search_params={"q": "python"},
            alert_enabled=False,
            alert_frequency="daily",
            result_count=42,
        )
        assert search.alert_enabled is False
        assert search.result_count == 42


class TestModelsRegistered:
    def test_all_new_models_in_metadata(self):
        """All new models should be registered in Base metadata."""
        table_names = list(Base.metadata.tables.keys())
        assert "user_usage" in table_names
        assert "outreach_templates" in table_names
        assert "market_snapshots" in table_names
        assert "saved_searches" in table_names

    def test_new_models_have_columns(self):
        """Verify models have expected columns."""
        usage_cols = {c.name for c in UserUsage.__table__.columns}
        assert "user_id" in usage_cols
        assert "feature" in usage_cols

        tpl_cols = {c.name for c in OutreachTemplate.__table__.columns}
        assert "name" in tpl_cols
        assert "body_template" in tpl_cols

        snap_cols = {c.name for c in MarketSnapshot.__table__.columns}
        assert "total_jobs" in snap_cols
        assert "top_skills" in snap_cols

        search_cols = {c.name for c in SavedSearch.__table__.columns}
        assert "search_params" in search_cols
        assert "alert_enabled" in search_cols
