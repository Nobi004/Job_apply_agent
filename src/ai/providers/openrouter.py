"""OpenRouter LLM provider.

OpenRouter provides a unified API to access 100+ LLM providers.
Uses OpenAI-compatible format with extra headers for attribution.

Docs: https://openrouter.ai/docs/api-reference/overview
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional

from ..client import BaseLLMClient, LLMResponse

logger = logging.getLogger(__name__)

# Fallback pricing per 1M tokens (USD) — used only if response lacks cost field
# Source: https://openrouter.ai/models (as of Sep 2026)
MODEL_PRICING = {
    # DeepSeek
    "deepseek/deepseek-chat": {"input": 0.14, "output": 0.28},
    "deepseek/deepseek-r1": {"input": 0.55, "output": 2.19},
    # Anthropic
    "anthropic/claude-sonnet-4": {"input": 3.00, "output": 15.00},
    "anthropic/claude-3.5-sonnet": {"input": 3.00, "output": 15.00},
    "anthropic/claude-3.5-haiku": {"input": 0.80, "output": 4.00},
    "anthropic/claude-3-haiku": {"input": 0.25, "output": 1.25},
    # OpenAI
    "openai/gpt-4o": {"input": 2.50, "output": 10.00},
    "openai/gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "openai/o3-mini": {"input": 1.10, "output": 4.40},
    # Google
    "google/gemini-2.0-flash-001": {"input": 0.10, "output": 0.40},
    "google/gemini-2.5-pro-preview": {"input": 1.25, "output": 10.00},
    "google/gemini-1.5-flash": {"input": 0.075, "output": 0.30},
    # Meta
    "meta-llama/llama-3.1-8b-instruct": {"input": 0.05, "output": 0.10},
    "meta-llama/llama-3.1-70b-instruct": {"input": 0.52, "output": 0.75},
    "meta-llama/llama-3.1-405b-instruct": {"input": 2.00, "output": 3.00},
    # Mistral
    "mistralai/mistral-large-latest": {"input": 2.00, "output": 6.00},
    "mistralai/mistral-small-latest": {"input": 0.10, "output": 0.30},
    # Qwen
    "qwen/qwen-2.5-72b-instruct": {"input": 0.50, "output": 1.00},
}

# Default fallback pricing
DEFAULT_PRICING = {"input": 0.50, "output": 1.50}


class OpenRouterClient(BaseLLMClient):
    """OpenRouter API client.

    OpenRouter is OpenAI-compatible, so we use the openai SDK with a custom
    base URL and extra headers for attribution.

    Usage:
        client = OpenRouterClient(
            model="deepseek/deepseek-chat",
            api_key="sk-or-v1-...",
        )
        response = client.generate("Hello, world!")
    """

    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(
        self,
        model: str = "deepseek/deepseek-chat",
        api_key: str = "",
        base_url: Optional[str] = None,
        app_name: str = "CareerOS",
        app_url: str = "https://github.com/careeros",
        **kwargs,
    ):
        self.model = model or "deepseek/deepseek-chat"
        self.api_key = api_key
        self.base_url = base_url or self.BASE_URL
        self.app_name = app_name
        self.app_url = app_url
        self._client = None

    def _get_client(self):
        if self._client is None:
            import openai

            kwargs = {
                "api_key": self.api_key,
                "base_url": self.base_url,
                "default_headers": {
                    "HTTP-Referer": self.app_url,
                    "X-OpenRouter-Title": self.app_name,
                },
            }
            self._client = openai.OpenAI(**kwargs)
        return self._client

    def _calculate_cost(
        self, prompt_tokens: int, completion_tokens: int, reported_cost: Optional[float] = None
    ) -> float:
        """Calculate cost. Prefer OpenRouter's reported cost, fall back to our pricing table."""
        if isinstance(reported_cost, (int, float)) and reported_cost > 0:
            return reported_cost

        pricing = MODEL_PRICING.get(self.model, DEFAULT_PRICING)
        return (prompt_tokens * pricing["input"] + completion_tokens * pricing["output"]) / 1_000_000

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stop: Optional[List[str]] = None,
    ) -> LLMResponse:
        client = self._get_client()
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        start = time.monotonic()
        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stop=stop or [],
        )
        latency_ms = (time.monotonic() - start) * 1000

        choice = response.choices[0]
        usage = response.usage
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0

        # OpenRouter returns cost in usage.cost (in credits/USD)
        reported_cost = None
        if usage and hasattr(usage, "cost"):
            reported_cost = getattr(usage, "cost", None)
        cost = self._calculate_cost(prompt_tokens, completion_tokens, reported_cost)

        return LLMResponse(
            content=choice.message.content or "",
            model=response.model or self.model,
            provider="openrouter",
            tokens_used=prompt_tokens + completion_tokens,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost,
            latency_ms=latency_ms,
            metadata={
                "route": getattr(response, "model", self.model),
                "generation_id": getattr(response, "id", None),
            },
        )

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> LLMResponse:
        client = self._get_client()

        start = time.monotonic()
        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        latency_ms = (time.monotonic() - start) * 1000

        choice = response.choices[0]
        usage = response.usage
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0

        reported_cost = None
        if usage and hasattr(usage, "cost"):
            reported_cost = getattr(usage, "cost", None)
        cost = self._calculate_cost(prompt_tokens, completion_tokens, reported_cost)

        return LLMResponse(
            content=choice.message.content or "",
            model=response.model or self.model,
            provider="openrouter",
            tokens_used=prompt_tokens + completion_tokens,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost,
            latency_ms=latency_ms,
            metadata={
                "route": getattr(response, "model", self.model),
                "generation_id": getattr(response, "id", None),
            },
        )

    def is_available(self) -> bool:
        try:
            client = self._get_client()
            client.models.list()
            return True
        except Exception:
            return False
