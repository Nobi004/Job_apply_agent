"""Tests for Sprint 7C: Personalized Outreach Engine.

Tests OutreachEngine and LinkedInAutomation.
"""
import os

import pytest

os.environ.setdefault("LLM_PROVIDER", "ollama")
os.environ.setdefault("LLM_MODEL", "test-model")

from src.ai.features.outreach_engine import OutreachEngine, OutreachPlan, OutreachVariant
from src.automation.linkedin import LinkedInAutomation, LinkedInStrategy, LinkedInInteraction

# ── Sample Data ──

RECIPIENT = {
    "name": "Sarah Chen",
    "role": "Engineering Manager",
    "company": "Anthropic",
    "linkedin_url": "https://linkedin.com/in/sarahchen",
    "shared_connections": ["John Smith"],
    "recent_posts": [{"topic": "Building safe AI systems", "date": "2024-01-15"}],
}

CANDIDATE = {
    "name": "Alex Rivera",
    "title": "AI Engineer",
    "skills": ["python", "pytorch", "transformers", "fastapi"],
    "experience_years": 5,
    "achievements": ["Built LLM system serving 100K requests/day"],
}

JOB_CONTEXT = {
    "title": "Senior AI Engineer",
    "description": "Build production LLM systems",
    "company": "Anthropic",
}

TARGET_PROFILES = [
    {"name": "Alice", "url": "https://linkedin.com/in/alice", "role": "ML Lead",
     "company": "Google", "shared_connections": ["Bob"]},
    {"name": "Bob", "url": "https://linkedin.com/in/bob", "role": "AI Researcher",
     "company": "OpenAI"},
    {"name": "Carol", "url": "https://linkedin.com/in/carol", "role": "CTO",
     "company": "Anthropic", "skills_to_endorse": ["python", "ml"]},
]


# ─────────────────────────────────────────────────────
# OutreachEngine Tests
# ─────────────────────────────────────────────────────

class TestOutreachEngine:
    def test_generate_returns_plan(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, CANDIDATE, JOB_CONTEXT)
        assert isinstance(plan, OutreachPlan)
        assert plan.source == "fallback"

    def test_plan_has_variants(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, CANDIDATE, JOB_CONTEXT)
        assert len(plan.variants) >= 2

    def test_cold_email_variant(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, channels=["cold_email"])
        emails = [v for v in plan.variants if v.channel == "cold_email"]
        assert len(emails) == 1
        assert emails[0].subject != ""

    def test_linkedin_dm_variant(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, channels=["linkedin_dm"])
        dms = [v for v in plan.variants if v.channel == "linkedin_dm"]
        assert len(dms) == 1
        assert len(dms[0].body) > 0

    def test_follow_up_variant(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, channels=["follow_up"])
        followups = [v for v in plan.variants if v.channel == "follow_up"]
        assert len(followups) == 1

    def test_referral_variant(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, channels=["referral_request"])
        referrals = [v for v in plan.variants if v.channel == "referral_request"]
        assert len(referrals) == 1

    def test_recipient_name_in_plan(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT)
        assert plan.recipient_name == "Sarah Chen"
        assert plan.recipient_role == "Engineering Manager"
        assert plan.company == "Anthropic"

    def test_personalization_notes(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT)
        assert len(plan.personalization_notes) > 0
        assert any("John Smith" in n for n in plan.personalization_notes)

    def test_shared_connections_reference(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, channels=["cold_email"])
        body = plan.variants[0].body
        assert "John Smith" in body

    def test_recent_post_reference(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT)
        notes = plan.personalization_notes
        assert any("recent post" in n.lower() for n in notes)

    def test_timing_advice(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT)
        assert len(plan.timing_advice) > 0

    def test_multiple_channels(self):
        engine = OutreachEngine()
        plan = engine.generate(
            RECIPIENT, channels=["cold_email", "linkedin_dm", "follow_up"]
        )
        channels = {v.channel for v in plan.variants}
        assert len(channels) == 3

    def test_to_dict(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT)
        d = plan.to_dict()
        assert "variants" in d
        assert "personalization_notes" in d
        assert "source" in d

    def test_empty_recipient(self):
        engine = OutreachEngine()
        plan = engine.generate({})
        assert plan.source == "fallback"

    def test_call_to_action(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, channels=["cold_email"])
        assert plan.variants[0].call_to_action != ""

    def test_tone_respected(self):
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, tone="casual")
        assert plan.variants[0].tone == "casual"


# ─────────────────────────────────────────────────────
# LinkedInAutomation Tests
# ─────────────────────────────────────────────────────

class TestLinkedInAutomation:
    def test_plan_outreach(self):
        li = LinkedInAutomation()
        strategy = li.plan_outreach(TARGET_PROFILES)
        assert isinstance(strategy, LinkedInStrategy)
        assert strategy.source == "fallback"

    def test_connection_requests(self):
        li = LinkedInAutomation()
        strategy = li.plan_outreach(TARGET_PROFILES)
        assert len(strategy.connection_requests) == 3

    def test_messages(self):
        li = LinkedInAutomation()
        strategy = li.plan_outreach(TARGET_PROFILES)
        assert len(strategy.messages) == 3

    def test_connection_message_personalized(self):
        li = LinkedInAutomation()
        strategy = li.plan_outreach(TARGET_PROFILES)
        alice_msg = [m for m in strategy.connection_requests if m["name"] == "Alice"][0]
        assert "Bob" in alice_msg["message"]

    def test_daily_limits(self):
        li = LinkedInAutomation()
        strategy = li.plan_outreach(TARGET_PROFILES)
        assert strategy.daily_limits["connection_requests"] == 20
        assert strategy.daily_limits["messages"] == 50

    def test_schedule(self):
        li = LinkedInAutomation()
        strategy = li.plan_outreach(TARGET_PROFILES)
        assert len(strategy.schedule) > 0

    def test_record_interaction(self):
        li = LinkedInAutomation()
        interaction = li.record_interaction(
            "connection_request", recipient_name="Alice", message="Hello"
        )
        assert interaction.interaction_type == "connection_request"
        assert interaction.recipient_name == "Alice"
        assert interaction.status == "pending"

    def test_check_daily_limit(self):
        li = LinkedInAutomation()
        assert li.check_daily_limit("connection_requests") is True
        for _ in range(20):
            li._daily_counts["connection_requests"] = li._daily_counts.get("connection_requests", 0) + 1
        assert li.check_daily_limit("connection_requests") is False

    def test_interaction_history(self):
        li = LinkedInAutomation()
        li.record_interaction("connection_request", recipient_name="A")
        li.record_interaction("message", recipient_name="B")
        li.record_interaction("connection_request", recipient_name="C")
        history = li.get_interaction_history("connection_request")
        assert len(history) == 2

    def test_get_stats(self):
        li = LinkedInAutomation()
        li.record_interaction("connection_request")
        li.record_interaction("connection_request")
        li.record_interaction("message")
        stats = li.get_stats()
        assert stats["connection_request"] == 2
        assert stats["message"] == 1

    def test_to_dict(self):
        li = LinkedInAutomation()
        strategy = li.plan_outreach(TARGET_PROFILES)
        d = strategy.to_dict()
        assert "connection_requests" in d
        assert "messages" in d
        assert "source" in d

    def test_endorsements(self):
        li = LinkedInAutomation()
        strategy = li.plan_outreach(TARGET_PROFILES)
        assert len(strategy.endorsements) == 1
        assert strategy.endorsements[0]["name"] == "Carol"

    def test_empty_targets(self):
        li = LinkedInAutomation()
        strategy = li.plan_outreach([])
        assert len(strategy.connection_requests) == 0


# ─────────────────────────────────────────────────────
# Integration Tests
# ─────────────────────────────────────────────────────

class TestSprint7CIntegration:
    def test_outreach_pipeline(self):
        # 1. Generate outreach
        engine = OutreachEngine()
        plan = engine.generate(RECIPIENT, CANDIDATE, JOB_CONTEXT)
        assert len(plan.variants) > 0

        # 2. Plan LinkedIn strategy
        li = LinkedInAutomation()
        strategy = li.plan_outreach(TARGET_PROFILES, CANDIDATE)
        assert len(strategy.connection_requests) > 0

        # 3. Record interactions
        for cr in strategy.connection_requests[:3]:
            li.record_interaction(
                "connection_request",
                recipient_name=cr["name"],
                message=cr["message"],
            )
        stats = li.get_stats()
        assert stats.get("connection_request", 0) == 3

    def test_multi_channel_outreach(self):
        engine = OutreachEngine()
        channels = ["cold_email", "linkedin_dm", "follow_up", "referral_request"]
        plan = engine.generate(RECIPIENT, CANDIDATE, JOB_CONTEXT, channels=channels)
        assert len(plan.variants) == 4
        variant_channels = {v.channel for v in plan.variants}
        assert variant_channels == set(channels)
