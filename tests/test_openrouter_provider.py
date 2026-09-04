"""Tests for OpenRouter LLM provider.

All tests use mocks — no real API calls.
"""
import os
from unittest.mock import MagicMock, patch

import pytest

from src.ai.providers.openrouter import OpenRouterClient, MODEL_PRICING, DEFAULT_PRICING
from src.ai.client import LLMResponse


class TestOpenRouterClient:
    def test_init_defaults(self):
        client = OpenRouterClient()
        assert client.model == "deepseek/deepseek-chat"
        assert client.base_url == "https://openrouter.ai/api/v1"

    def test_init_custom(self):
        client = OpenRouterClient(
            model="anthropic/claude-3.5-sonnet",
            api_key="sk-or-v1-test",
            app_name="TestApp",
            app_url="https://example.com",
        )
        assert client.model == "anthropic/claude-3.5-sonnet"
        assert client.api_key == "sk-or-v1-test"
        assert client.app_name == "TestApp"
        assert client.app_url == "https://example.com"

    def test_init_fallback_model(self):
        client = OpenRouterClient(model="")
        assert client.model == "deepseek/deepseek-chat"

    def test_calculate_cost_with_reported_cost(self):
        client = OpenRouterClient()
        cost = client._calculate_cost(1000, 500, reported_cost=0.0042)
        assert cost == 0.0042

    def test_calculate_cost_without_reported_cost(self):
        client = OpenRouterClient(model="deepseek/deepseek-chat")
        cost = client._calculate_cost(1000, 500, reported_cost=None)
        # (1000 * 0.14 + 500 * 0.28) / 1_000_000 = 0.00028
        assert abs(cost - 0.00028) < 1e-10

    def test_calculate_cost_unknown_model(self):
        client = OpenRouterClient(model="unknown/model")
        cost = client._calculate_cost(1000, 1000, reported_cost=None)
        # Uses DEFAULT_PRICING: (1000 * 0.50 + 1000 * 1.50) / 1_000_000 = 0.002
        assert abs(cost - 0.002) < 1e-10

    def test_calculate_cost_prefers_reported_over_table(self):
        client = OpenRouterClient(model="deepseek/deepseek-chat")
        # Reported cost takes precedence over pricing table
        cost = client._calculate_cost(10000, 10000, reported_cost=0.01)
        assert cost == 0.01

    def test_calculate_cost_reported_zero_falls_back(self):
        client = OpenRouterClient(model="deepseek/deepseek-chat")
        # reported_cost=0 means not available, fall back to table
        cost = client._calculate_cost(1000, 500, reported_cost=0)
        assert abs(cost - 0.00028) < 1e-10

    def test_base_url_constant(self):
        assert OpenRouterClient.BASE_URL == "https://openrouter.ai/api/v1"

    @patch("src.ai.providers.openrouter.OpenRouterClient._get_client")
    def test_generate_builds_messages(self, mock_get_client):
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        # Mock response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content="Hello!"))]
        mock_response.usage = MagicMock(prompt_tokens=10, completion_tokens=5)
        mock_response.model = "deepseek/deepseek-chat"
        mock_response.id = "gen-test-123"
        mock_client.chat.completions.create.return_value = mock_response

        client = OpenRouterClient(api_key="test-key")
        result = client.generate("Hi there", system="You are helpful", temperature=0.5, max_tokens=100)

        assert isinstance(result, LLMResponse)
        assert result.content == "Hello!"
        assert result.provider == "openrouter"
        assert result.model == "deepseek/deepseek-chat"

        # Verify messages format
        call_kwargs = mock_client.chat.completions.create.call_args
        messages = call_kwargs.kwargs["messages"]
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[0]["content"] == "You are helpful"
        assert messages[1]["role"] == "user"
        assert messages[1]["content"] == "Hi there"

    @patch("src.ai.providers.openrouter.OpenRouterClient._get_client")
    def test_generate_no_system(self, mock_get_client):
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content="Reply"))]
        mock_response.usage = MagicMock(prompt_tokens=5, completion_tokens=3)
        mock_response.model = "deepseek/deepseek-chat"
        mock_client.chat.completions.create.return_value = mock_response

        client = OpenRouterClient(api_key="test-key")
        result = client.generate("Hello")

        call_kwargs = mock_client.chat.completions.create.call_args
        messages = call_kwargs.kwargs["messages"]
        assert len(messages) == 1
        assert messages[0]["role"] == "user"

    @patch("src.ai.providers.openrouter.OpenRouterClient._get_client")
    def test_chat(self, mock_get_client):
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content="Chat reply"))]
        mock_response.usage = MagicMock(prompt_tokens=8, completion_tokens=4)
        mock_response.model = "deepseek/deepseek-chat"
        mock_client.chat.completions.create.return_value = mock_response

        client = OpenRouterClient(api_key="test-key")
        messages = [
            {"role": "system", "content": "Be helpful"},
            {"role": "user", "content": "Hi"},
        ]
        result = client.chat(messages, temperature=0.3, max_tokens=500)

        assert result.content == "Chat reply"
        assert result.provider == "openrouter"

        call_kwargs = mock_client.chat.completions.create.call_args
        assert call_kwargs.kwargs["temperature"] == 0.3
        assert call_kwargs.kwargs["max_tokens"] == 500

    @patch("src.ai.providers.openrouter.OpenRouterClient._get_client")
    def test_generate_with_cost_from_api(self, mock_get_client):
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content="Done"))]
        mock_response.usage = MagicMock(
            prompt_tokens=1000,
            completion_tokens=500,
            cost=0.005,
        )
        mock_response.model = "deepseek/deepseek-chat"
        mock_client.chat.completions.create.return_value = mock_response

        client = OpenRouterClient(api_key="test-key")
        result = client.generate("Test")

        assert result.cost_usd == 0.005  # Uses API-reported cost
        assert result.tokens_used == 1500
        assert result.prompt_tokens == 1000
        assert result.completion_tokens == 500

    @patch("src.ai.providers.openrouter.OpenRouterClient._get_client")
    def test_generate_handles_none_usage(self, mock_get_client):
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content="Done"))]
        mock_response.usage = None
        mock_response.model = "deepseek/deepseek-chat"
        mock_client.chat.completions.create.return_value = mock_response

        client = OpenRouterClient(api_key="test-key")
        result = client.generate("Test")

        assert result.tokens_used == 0
        assert result.cost_usd >= 0

    @patch("src.ai.providers.openrouter.OpenRouterClient._get_client")
    def test_generate_captures_metadata(self, mock_get_client):
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client

        mock_response = MagicMock()
        mock_response.choices = [MagicMock(message=MagicMock(content="Done"))]
        mock_response.usage = MagicMock(prompt_tokens=10, completion_tokens=5)
        mock_response.model = "anthropic/claude-3.5-sonnet"
        mock_response.id = "gen-abc123"
        mock_client.chat.completions.create.return_value = mock_response

        client = OpenRouterClient(api_key="test-key")
        result = client.generate("Test")

        assert result.metadata["generation_id"] == "gen-abc123"
        assert result.model == "anthropic/claude-3.5-sonnet"

    def test_headers_configured(self):
        client = OpenRouterClient(
            api_key="test-key",
            app_name="MyApp",
            app_url="https://myapp.com",
        )
        # Headers are set in _get_client, just verify they're stored
        assert client.app_name == "MyApp"
        assert client.app_url == "https://myapp.com"

    def test_pricing_table_covers_popular_models(self):
        expected_models = [
            "deepseek/deepseek-chat",
            "deepseek/deepseek-r1",
            "anthropic/claude-sonnet-4",
            "anthropic/claude-3.5-sonnet",
            "anthropic/claude-3.5-haiku",
            "openai/gpt-4o",
            "openai/gpt-4o-mini",
            "google/gemini-2.0-flash-001",
            "meta-llama/llama-3.1-8b-instruct",
        ]
        for model in expected_models:
            assert model in MODEL_PRICING, f"Missing pricing for {model}"
            assert MODEL_PRICING[model]["input"] >= 0
            assert MODEL_PRICING[model]["output"] >= 0


class TestOpenRouterFactory:
    @patch.dict(os.environ, {"LLM_PROVIDER": "openrouter", "LLM_MODEL": "deepseek/deepseek-chat", "OPENROUTER_API_KEY": "test-key"})
    def test_create_openrouter(self):
        from src.ai.providers import create_client
        client = create_client(provider="openrouter", model="deepseek/deepseek-chat", api_key="test-key")
        assert isinstance(client, OpenRouterClient)
        assert client.model == "deepseek/deepseek-chat"

    @patch.dict(os.environ, {"LLM_PROVIDER": "openrouter", "LLM_MODEL": "", "OPENROUTER_API_KEY": "test-key"})
    def test_create_openrouter_uses_env_key(self):
        from src.ai.providers import create_client
        client = create_client(provider="openrouter")
        assert isinstance(client, OpenRouterClient)
        assert client.api_key == "test-key"

    @patch.dict(os.environ, {"LLM_PROVIDER": "openrouter", "LLM_MODEL": "anthropic/claude-3.5-sonnet", "LLM_API_KEY": "llm-key"})
    def test_create_openrouter_fallback_to_llm_api_key(self):
        from src.ai.providers import create_client
        client = create_client(provider="openrouter")
        assert isinstance(client, OpenRouterClient)
        assert client.api_key == "llm-key"
