"""Tests for Sprint 6A: LLM Core Infrastructure.

Tests the LLM client abstraction, providers, token manager, cache, and prompt templates.
All provider tests use mocks — no real API calls.
"""
import json
import os
import sqlite3
import tempfile
import time
from pathlib import Path
from unittest.mock import MagicMock, patch, AsyncMock

import pytest

# Ensure test env
os.environ.setdefault("LLM_PROVIDER", "ollama")
os.environ.setdefault("LLM_MODEL", "test-model")
os.environ.setdefault("LLM_API_KEY", "")


# ─────────────────────────────────────────────────────
# LLMClient + BaseLLMClient
# ─────────────────────────────────────────────────────

from src.ai.client import LLMClient, LLMResponse, BaseLLMClient


class MockProvider(BaseLLMClient):
    """Mock LLM provider for testing."""

    def __init__(self, response_text="Hello from mock", should_fail=False):
        self.response_text = response_text
        self.should_fail = should_fail
        self.call_count = 0

    def generate(self, prompt, system=None, temperature=0.7, max_tokens=2000, stop=None):
        self.call_count += 1
        if self.should_fail:
            raise ConnectionError("Mock provider failure")
        return LLMResponse(
            content=self.response_text,
            model="mock-model",
            provider="mock",
            tokens_used=50,
            prompt_tokens=20,
            completion_tokens=30,
            cost_usd=0.001,
        )

    def chat(self, messages, temperature=0.7, max_tokens=2000):
        self.call_count += 1
        if self.should_fail:
            raise ConnectionError("Mock provider failure")
        return LLMResponse(
            content=self.response_text,
            model="mock-model",
            provider="mock",
            tokens_used=50,
            prompt_tokens=20,
            completion_tokens=30,
            cost_usd=0.001,
        )

    def is_available(self):
        return not self.should_fail


class TestLLMResponse:
    def test_response_defaults(self):
        r = LLMResponse(content="test", model="m", provider="p")
        assert r.content == "test"
        assert r.tokens_used == 0
        assert r.cost_usd == 0.0
        assert r.cached is False
        assert r.metadata == {}

    def test_response_with_values(self):
        r = LLMResponse(
            content="hi", model="gpt", provider="openai",
            tokens_used=100, prompt_tokens=40, completion_tokens=60,
            cost_usd=0.005, latency_ms=123.4, cached=True,
        )
        assert r.tokens_used == 100
        assert r.prompt_tokens == 40
        assert r.completion_tokens == 60
        assert r.cost_usd == 0.005
        assert r.latency_ms == 123.4
        assert r.cached is True


class TestLLMClient:
    def test_generate_basic(self):
        provider = MockProvider("Generated text")
        client = LLMClient(provider=provider)
        response = client.generate("Write a cover letter")
        assert response.content == "Generated text"
        assert response.provider == "mock"

    def test_generate_with_system_prompt(self):
        provider = MockProvider()
        client = LLMClient(provider=provider)
        response = client.generate("test prompt", system="You are helpful")
        assert response.content == "Hello from mock"

    def test_generate_passes_parameters(self):
        provider = MockProvider()
        client = LLMClient(provider=provider)
        client.generate("test", temperature=0.3, max_tokens=500)
        assert provider.call_count == 1

    def test_chat_basic(self):
        provider = MockProvider("Chat response")
        client = LLMClient(provider=provider)
        messages = [
            {"role": "system", "content": "You are helpful"},
            {"role": "user", "content": "Hello"},
        ]
        response = client.chat(messages)
        assert response.content == "Chat response"

    def test_is_available(self):
        provider = MockProvider()
        client = LLMClient(provider=provider)
        assert client.is_available() is True

    def test_is_available_when_broken(self):
        provider = MockProvider(should_fail=True)
        client = LLMClient(provider=provider)
        assert client.is_available() is False


class TestLLMClientWithTokenManager:
    def test_records_usage(self):
        from src.ai.tokens import TokenManager
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            provider = MockProvider()
            client = LLMClient(provider=provider, token_manager=tm)
            client.generate("test prompt")
            usage = tm.get_today_usage()
            assert usage.requests == 1
            assert usage.prompt_tokens == 20
            assert usage.completion_tokens == 30
            assert usage.cost_usd == 0.001

    def test_blocks_when_budget_exceeded(self):
        from src.ai.tokens import TokenManager
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=0.0, data_dir=tmpdir)
            provider = MockProvider()
            client = LLMClient(provider=provider, token_manager=tm)
            with pytest.raises(ValueError, match="budget exceeded"):
                client.generate("test")

    def test_records_chat_usage(self):
        from src.ai.tokens import TokenManager
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            provider = MockProvider()
            client = LLMClient(provider=provider, token_manager=tm)
            client.chat([{"role": "user", "content": "hi"}])
            assert tm.get_today_usage().requests == 1


class TestLLMClientWithCache:
    def test_cache_hit(self):
        from src.ai.cache import PromptCache
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"))
            provider = MockProvider("Cached result")
            client = LLMClient(provider=provider, cache=cache)

            # First call — cache miss
            r1 = client.generate("What is Python?", use_cache=True)
            assert r1.cached is False
            assert provider.call_count == 1

            # Second call — cache hit
            r2 = client.generate("What is Python?", use_cache=True)
            assert r2.cached is True
            assert r2.content == "Cached result"
            assert provider.call_count == 1  # No new call

    def test_cache_disabled(self):
        from src.ai.cache import PromptCache
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"))
            provider = MockProvider()
            client = LLMClient(provider=provider, cache=cache)

            client.generate("test", use_cache=False)
            client.generate("test", use_cache=False)
            assert provider.call_count == 2


class TestBaseLLMClientInterface:
    def test_cannot_instantiate_abstract(self):
        with pytest.raises(TypeError):
            BaseLLMClient()


# ─────────────────────────────────────────────────────
# Provider Factory
# ─────────────────────────────────────────────────────

from src.ai.providers import create_client


class TestProviderFactory:
    def test_create_mock_provider_not_in_factory(self):
        with pytest.raises(ValueError, match="Unknown LLM provider"):
            create_client(provider="nonexistent")

    @patch.dict(os.environ, {"LLM_PROVIDER": "ollama", "LLM_MODEL": "llama3", "OLLAMA_BASE_URL": "http://localhost:11434"})
    def test_create_ollama(self):
        client = create_client(provider="ollama", model="llama3")
        from src.ai.providers.ollama import OllamaClient
        assert isinstance(client, OllamaClient)

    @patch.dict(os.environ, {"LLM_PROVIDER": "openai", "LLM_MODEL": "gpt-4o-mini", "LLM_API_KEY": "test-key"})
    def test_create_openai(self):
        client = create_client(provider="openai", model="gpt-4o-mini", api_key="test-key")
        from src.ai.providers.openai import OpenAIClient
        assert isinstance(client, OpenAIClient)

    @patch.dict(os.environ, {"LLM_PROVIDER": "anthropic", "LLM_MODEL": "claude-3-5-haiku-20241022", "LLM_API_KEY": "test-key"})
    def test_create_anthropic(self):
        client = create_client(provider="anthropic", model="claude-3-5-haiku-20241022", api_key="test-key")
        from src.ai.providers.anthropic import AnthropicClient
        assert isinstance(client, AnthropicClient)

    @patch.dict(os.environ, {"LLM_PROVIDER": "litellm", "LLM_MODEL": "gpt-4o-mini", "LLM_API_KEY": "test-key"})
    def test_create_litellm(self):
        client = create_client(provider="litellm", model="gpt-4o-mini", api_key="test-key")
        from src.ai.providers.litellm import LiteLLMClient
        assert isinstance(client, LiteLLMClient)


# ─────────────────────────────────────────────────────
# Token Manager
# ─────────────────────────────────────────────────────

from src.ai.tokens import TokenManager, DailyUsage


class TestTokenManager:
    def test_init_creates_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=5.0, data_dir=tmpdir)
            assert tm.daily_budget_usd == 5.0

    def test_record_usage(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            tm.record_usage("openai", "gpt-4o-mini", 100, 200, 0.005)
            usage = tm.get_today_usage()
            assert usage.total_tokens == 300
            assert usage.prompt_tokens == 100
            assert usage.completion_tokens == 200
            assert usage.cost_usd == 0.005
            assert usage.requests == 1

    def test_record_multiple_usages(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            tm.record_usage("openai", "gpt-4o-mini", 100, 200, 0.005)
            tm.record_usage("anthropic", "claude-3-5-haiku", 50, 100, 0.003)
            usage = tm.get_today_usage()
            assert usage.total_tokens == 450
            assert usage.requests == 2
            assert abs(usage.cost_usd - 0.008) < 1e-10

    def test_can_spend_within_budget(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=5.0, data_dir=tmpdir)
            tm.record_usage("openai", "gpt-4o-mini", 1000, 2000, 1.00)
            assert tm.can_spend() is True

    def test_can_spend_exceeds_budget(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=1.0, data_dir=tmpdir)
            tm.record_usage("openai", "gpt-4o-mini", 10000, 20000, 2.00)
            assert tm.can_spend() is False

    def test_persistence_across_instances(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm1 = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            tm1.record_usage("openai", "gpt-4o-mini", 100, 200, 0.01)

            tm2 = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            usage = tm2.get_today_usage()
            assert usage.requests == 1
            assert usage.cost_usd == 0.01

    def test_get_usage_history(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            tm.record_usage("openai", "gpt-4o-mini", 100, 200, 0.01)
            history = tm.get_usage_history()
            assert len(history) >= 1

    def test_get_total_cost(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            tm.record_usage("openai", "gpt-4o-mini", 100, 200, 0.05)
            total = tm.get_total_cost()
            assert total == 0.05

    def test_reset_daily(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            tm.record_usage("openai", "gpt-4o-mini", 100, 200, 0.01)
            tm.reset_daily()
            usage = tm.get_today_usage()
            assert usage.requests == 0

    def test_set_budget(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=5.0, data_dir=tmpdir)
            tm.set_budget(20.0)
            assert tm.daily_budget_usd == 20.0

    def test_by_provider_tracking(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            tm.record_usage("openai", "gpt-4o-mini", 100, 200, 0.01)
            tm.record_usage("anthropic", "claude-3-5-haiku", 50, 100, 0.02)
            usage = tm.get_today_usage()
            assert "openai:gpt-4o-mini" in usage.by_provider
            assert "anthropic:claude-3-5-haiku" in usage.by_provider


# ─────────────────────────────────────────────────────
# Prompt Cache
# ─────────────────────────────────────────────────────

from src.ai.cache import PromptCache


class TestPromptCache:
    def test_set_and_get(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"))
            cache.set("What is Python?", "Python is a programming language.")
            result = cache.get("What is Python?")
            assert result == "Python is a programming language."

    def test_cache_miss(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"))
            result = cache.get("nonexistent prompt")
            assert result is None

    def test_different_prompts_different_entries(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"))
            cache.set("prompt1", "response1")
            cache.set("prompt2", "response2")
            assert cache.get("prompt1") == "response1"
            assert cache.get("prompt2") == "response2"

    def test_cache_expiry(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"), ttl=1)
            cache.set("test prompt", "cached response")
            # Simulate expiry
            time.sleep(1.1)
            result = cache.get("test prompt")
            assert result is None

    def test_invalidate(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"))
            cache.set("test", "response")
            cache.invalidate("test")
            assert cache.get("test") is None

    def test_clear_all(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"))
            cache.set("a", "1")
            cache.set("b", "2")
            cache.clear_all()
            assert cache.get("a") is None
            assert cache.get("b") is None

    def test_clear_expired(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"), ttl=1)
            cache.set("a", "1")
            time.sleep(1.1)
            removed = cache.clear_expired()
            assert removed >= 1

    def test_stats(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"))
            cache.set("a", "1")
            cache.get("a")  # hit
            cache.get("a")  # hit
            stats = cache.stats()
            assert stats["total_entries"] == 1
            assert stats["total_hits"] == 2

    def test_system_prompt_affects_key(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"))
            cache.set("prompt", "response1", system="system1")
            cache.set("prompt", "response2", system="system2")
            assert cache.get("prompt", system="system1") == "response1"
            assert cache.get("prompt", system="system2") == "response2"

    def test_overwrite_same_key(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cache = PromptCache(db_path=str(Path(tmpdir) / "test.db"))
            cache.set("key", "v1")
            cache.set("key", "v2")
            assert cache.get("key") == "v2"


# ─────────────────────────────────────────────────────
# Prompt Templates
# ─────────────────────────────────────────────────────

from src.ai.prompts.loader import PromptTemplate, PromptLibrary, render_prompt, get_library


class TestPromptTemplate:
    def test_basic_render(self):
        t = PromptTemplate(
            system="You are a writer",
            user="Write about {topic}",
        )
        result = t.format(topic="Python")
        assert result["system"] == "You are a writer"
        assert result["user"] == "Write about Python"

    def test_render_user_only(self):
        t = PromptTemplate(user="Tell me about {x}")
        assert t.render_user(x="AI") == "Tell me about AI"

    def test_render_system_only(self):
        t = PromptTemplate(system="Be helpful about {y}")
        assert t.render_system(y="code") == "Be helpful about code"

    def test_empty_system(self):
        t = PromptTemplate(user="Hello")
        result = t.format()
        assert result["system"] == ""

    def test_multiline(self):
        t = PromptTemplate(
            user="""Write about {topic}.
Be concise. Use {style} style."""
        )
        result = t.format(topic="AI", style="professional")
        assert "AI" in result["user"]
        assert "professional" in result["user"]


class TestPromptLibrary:
    def test_load_templates(self):
        lib = PromptLibrary()
        names = lib.list_templates()
        assert "cover_letter" in names
        assert "resume_bullets" in names
        assert "question_answer" in names
        assert "outreach_message" in names
        assert "interview_prep" in names
        assert "job_summary" in names
        assert "explain_match" in names

    def test_get_template(self):
        lib = PromptLibrary()
        template = lib.get("cover_letter")
        assert template is not None
        assert template.system != ""
        assert template.user != ""

    def test_get_nonexistent(self):
        lib = PromptLibrary()
        assert lib.get("nonexistent") is None

    def test_render_template(self):
        lib = PromptLibrary()
        result = lib.render(
            "cover_letter",
            candidate_profile="5yr Python dev",
            job_title="Senior Engineer",
            job_company="Acme",
            job_description="Build AI stuff",
        )
        assert "cover letter" in result["system"].lower()
        assert "5yr Python dev" in result["user"]

    def test_render_missing_template(self):
        lib = PromptLibrary()
        with pytest.raises(KeyError, match="not found"):
            lib.render("nonexistent", x="y")

    def test_add_template(self):
        lib = PromptLibrary()
        lib.add_template("custom", system="Be custom", user="Do {thing}")
        t = lib.get("custom")
        assert t is not None
        result = t.format(thing="magic")
        assert result["user"] == "Do magic"

    def test_global_library(self):
        lib1 = get_library()
        lib2 = get_library()
        assert lib1 is lib2  # Singleton


class TestConvenienceFunction:
    def test_render_prompt(self):
        result = render_prompt(
            "explain_match",
            job_title="Engineer",
            company="Acme",
            requirements="Python",
            candidate_skills="Python, ML",
            candidate_experience="3 years",
            candidate_location="Remote",
            candidate_salary_range="100k-150k",
            match_score="85",
        )
        assert "Engineer" in result["user"]
        assert "Acme" in result["user"]


# ─────────────────────────────────────────────────────
# Config Integration
# ─────────────────────────────────────────────────────

class TestConfigLLMSection:
    def test_config_has_llm_section(self):
        from src.config import load_config
        config = load_config()
        assert "llm" in config
        llm = config["llm"]
        assert "provider" in llm
        assert "model" in llm
        assert "max_tokens" in llm
        assert "temperature" in llm
        assert "daily_budget_usd" in llm
        assert "cache_enabled" in llm

    def test_llm_config_defaults(self):
        from src.config import load_config
        config = load_config()
        llm = config["llm"]
        assert isinstance(llm["max_tokens"], int)
        assert isinstance(llm["temperature"], float)
        assert isinstance(llm["daily_budget_usd"], float)
        assert isinstance(llm["cache_enabled"], bool)


# ─────────────────────────────────────────────────────
# Ollama Provider (unit tests only)
# ─────────────────────────────────────────────────────

from src.ai.providers.ollama import OllamaClient


class TestOllamaClient:
    def test_init_defaults(self):
        client = OllamaClient()
        assert client.model == "llama3.1"
        assert client.base_url == "http://localhost:11434"

    def test_init_custom(self):
        client = OllamaClient(model="mistral", base_url="http://custom:9999")
        assert client.model == "mistral"
        assert client.base_url == "http://custom:9999"

    @patch("src.ai.providers.ollama.requests")
    def test_generate_calls_api(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "message": {"content": "Ollama response"},
            "prompt_eval_count": 10,
            "eval_count": 20,
            "total_duration": 1000000,
        }
        mock_requests.post.return_value = mock_resp

        client = OllamaClient(model="llama3")
        response = client.generate("Hello")
        assert response.content == "Ollama response"
        assert response.provider == "ollama"
        assert response.tokens_used == 30
        assert response.cost_usd == 0.0

    @patch("src.ai.providers.ollama.requests")
    def test_generate_with_system(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "message": {"content": "Response"},
            "prompt_eval_count": 5,
            "eval_count": 10,
        }
        mock_requests.post.return_value = mock_resp

        client = OllamaClient()
        response = client.generate("test", system="Be helpful")
        assert response.content == "Response"

    @patch("src.ai.providers.ollama.requests.post")
    def test_generate_connection_error(self, mock_post):
        import requests as _requests
        mock_post.side_effect = _requests.ConnectionError("refused")

        client = OllamaClient()
        with pytest.raises(ConnectionError, match="Cannot connect"):
            client.generate("test")

    @patch("src.ai.providers.ollama.requests")
    def test_chat(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "message": {"content": "Chat reply"},
            "prompt_eval_count": 10,
            "eval_count": 15,
        }
        mock_requests.post.return_value = mock_resp

        client = OllamaClient()
        messages = [{"role": "user", "content": "hi"}]
        response = client.chat(messages)
        assert response.content == "Chat reply"

    @patch("src.ai.providers.ollama.requests")
    def test_list_models(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"models": [{"name": "llama3"}, {"name": "mistral"}]}
        mock_requests.get.return_value = mock_resp

        client = OllamaClient()
        models = client.list_models()
        assert models == ["llama3", "mistral"]

    @patch("src.ai.providers.ollama.requests")
    def test_list_models_error(self, mock_requests):
        mock_requests.get.side_effect = Exception("timeout")
        client = OllamaClient()
        models = client.list_models()
        assert models == []

    @patch("src.ai.providers.ollama.requests")
    def test_is_available_true(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_requests.get.return_value = mock_resp
        client = OllamaClient()
        assert client.is_available() is True

    @patch("src.ai.providers.ollama.requests")
    def test_is_available_false(self, mock_requests):
        mock_requests.get.side_effect = Exception("refused")
        client = OllamaClient()
        assert client.is_available() is False

    @patch("src.ai.providers.ollama.requests")
    def test_pull_model(self, mock_requests):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_requests.post.return_value = mock_resp
        client = OllamaClient()
        assert client.pull_model("llama3") is True


# ─────────────────────────────────────────────────────
# OpenAI Provider (unit tests only)
# ─────────────────────────────────────────────────────

from src.ai.providers.openai import OpenAIClient


class TestOpenAIClient:
    def test_init_defaults(self):
        client = OpenAIClient()
        assert client.model == "gpt-4o-mini"

    def test_init_custom(self):
        client = OpenAIClient(model="gpt-4o", api_key="sk-test")
        assert client.model == "gpt-4o"
        assert client.api_key == "sk-test"

    def test_calculate_cost(self):
        client = OpenAIClient(model="gpt-4o-mini")
        cost = client._calculate_cost(1000, 500)
        # (1000 * 0.15 + 500 * 0.60) / 1_000_000 = 0.00045
        assert abs(cost - 0.00045) < 1e-10

    def test_calculate_cost_unknown_model(self):
        client = OpenAIClient(model="unknown-model")
        cost = client._calculate_cost(1000, 1000)
        assert cost > 0  # Uses default pricing


# ─────────────────────────────────────────────────────
# Anthropic Provider (unit tests only)
# ─────────────────────────────────────────────────────

from src.ai.providers.anthropic import AnthropicClient


class TestAnthropicClient:
    def test_init_defaults(self):
        client = AnthropicClient()
        assert client.model == "claude-3-5-haiku-20241022"

    def test_init_custom(self):
        client = AnthropicClient(model="claude-3-5-sonnet-20241022", api_key="sk-ant-test")
        assert client.model == "claude-3-5-sonnet-20241022"
        assert client.api_key == "sk-ant-test"

    def test_calculate_cost(self):
        client = AnthropicClient(model="claude-3-5-haiku-20241022")
        cost = client._calculate_cost(1000, 500)
        # (1000 * 0.80 + 500 * 4.00) / 1_000_000 = 0.0028
        assert abs(cost - 0.0028) < 1e-10


# ─────────────────────────────────────────────────────
# LiteLLM Provider (unit tests only)
# ─────────────────────────────────────────────────────

from src.ai.providers.litellm import LiteLLMClient


class TestLiteLLMClient:
    def test_init_defaults(self):
        client = LiteLLMClient()
        assert client.model == "gpt-4o-mini"

    def test_init_custom(self):
        client = LiteLLMClient(model="anthropic/claude-3-5-haiku", api_key="test")
        assert client.model == "anthropic/claude-3-5-haiku"
        assert client.api_key == "test"


# ─────────────────────────────────────────────────────
# Integration: LLMClient + TokenManager + Cache
# ─────────────────────────────────────────────────────

class TestIntegration:
    def test_full_stack(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tm = TokenManager(daily_budget_usd=10.0, data_dir=tmpdir)
            cache = PromptCache(db_path=str(Path(tmpdir) / "cache.db"))
            provider = MockProvider("AI response")
            client = LLMClient(provider=provider, cache=cache, token_manager=tm)

            # First call
            r1 = client.generate("What is AI?")
            assert r1.content == "AI response"
            assert r1.cached is False

            # Second call (cached)
            r2 = client.generate("What is AI?")
            assert r2.cached is True
            assert provider.call_count == 1  # Only one actual call

            # Check token tracking
            usage = tm.get_today_usage()
            assert usage.requests == 1  # Only one API call

            # Different prompt
            r3 = client.generate("What is ML?")
            assert r3.cached is False
            assert provider.call_count == 2
