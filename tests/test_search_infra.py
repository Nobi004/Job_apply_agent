"""Tests for user agents and normalize_url."""
import pytest
from src.search.user_agents import get_random_ua, USER_AGENTS
from src.utils.helpers import normalize_url


class TestUserAgents:
    def test_returns_string(self):
        ua = get_random_ua()
        assert isinstance(ua, str)

    def test_returns_known_ua(self):
        # Run multiple times to increase confidence
        for _ in range(20):
            ua = get_random_ua()
            assert ua in USER_AGENTS

    def test_pool_has_multiple(self):
        assert len(USER_AGENTS) >= 5


class TestNormalizeUrl:
    def test_strips_trailing_slash(self):
        assert normalize_url("https://example.com/job/123/") == "https://example.com/job/123"

    def test_strips_query_params(self):
        assert normalize_url("https://example.com/job?ref=home") == "https://example.com/job"

    def test_strips_fragment(self):
        assert normalize_url("https://example.com/job#section") == "https://example.com/job"

    def test_empty_string(self):
        assert normalize_url("") == ""

    def test_none_like(self):
        assert normalize_url(None) == ""

    def test_preserves_path(self):
        assert normalize_url("https://example.com/jobs/ai-engineer") == "https://example.com/jobs/ai-engineer"

    def test_normalizes_netloc(self):
        assert normalize_url("https://WWW.Example.com/job") == "https://www.example.com/job"
