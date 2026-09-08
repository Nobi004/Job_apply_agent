"""Anthropic Claude LLM provider."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from ..client import BaseLLMClient, LLMResponse

logger = logging.getLogger(__name__)

MODEL_PRICING = {
    "claude-3-5-sonnet-20241022": {"input": 3.00, "output": 15.00},
    "claude-3-5-haiku-20241022": {"input": 0.80, "output": 4.00},
    "claude-3-opus-20240229": {"input": 15.00, "output": 75.00},
}


class AnthropicClient(BaseLLMClient):
    """Anthropic Claude API client."""

    def __init__(
        self,
        model: str = "claude-3-5-haiku-20241022",
        api_key: str = "",
        **kwargs,
    ):
        self.model = model or "claude-3-5-haiku-20241022"
        self.api_key = api_key
        self._client = None

    def _get_client(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic(api_key=self.api_key)
        return self._client

    def _calculate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        pricing = MODEL_PRICING.get(self.model, {"input": 0.80, "output": 4.00})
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

        kwargs: Dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system
        if stop:
            kwargs["stop_sequences"] = stop

        start = time.monotonic()
        response = client.messages.create(**kwargs)
        latency_ms = (time.monotonic() - start) * 1000

        content = ""
        for block in response.content:
            if hasattr(block, "text"):
                content += block.text

        prompt_tokens = response.usage.input_tokens
        completion_tokens = response.usage.output_tokens
        cost = self._calculate_cost(prompt_tokens, completion_tokens)

        return LLMResponse(
            content=content,
            model=self.model,
            provider="anthropic",
            tokens_used=prompt_tokens + completion_tokens,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost,
            latency_ms=latency_ms,
        )

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> LLMResponse:
        client = self._get_client()

        # Anthropic requires system as a separate param
        system_msg = ""
        user_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_msg = msg["content"]
            else:
                user_messages.append(msg)

        kwargs: Dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": user_messages,
        }
        if system_msg:
            kwargs["system"] = system_msg

        start = time.monotonic()
        response = client.messages.create(**kwargs)
        latency_ms = (time.monotonic() - start) * 1000

        content = ""
        for block in response.content:
            if hasattr(block, "text"):
                content += block.text

        prompt_tokens = response.usage.input_tokens
        completion_tokens = response.usage.output_tokens
        cost = self._calculate_cost(prompt_tokens, completion_tokens)

        return LLMResponse(
            content=content,
            model=self.model,
            provider="anthropic",
            tokens_used=prompt_tokens + completion_tokens,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost,
            latency_ms=latency_ms,
        )

    def is_available(self) -> bool:
        try:
            client = self._get_client()
            client.messages.create(
                model=self.model,
                max_tokens=10,
                messages=[{"role": "user", "content": "ping"}],
            )
            return True
        except Exception:
            return False
