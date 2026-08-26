"""LiteLLM universal provider — supports 100+ LLM providers."""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from ..client import BaseLLMClient, LLMResponse

logger = logging.getLogger(__name__)


class LiteLLMClient(BaseLLMClient):
    """LiteLLM client supporting OpenAI, Anthropic, Azure, Bedrock, Cohere, etc."""

    def __init__(
        self,
        model: str = "gpt-4o-mini",
        api_key: str = "",
        **kwargs,
    ):
        self.model = model or "gpt-4o-mini"
        self.api_key = api_key

    def _call(self, messages: List[Dict[str, str]], temperature: float, max_tokens: int) -> LLMResponse:
        import litellm

        litellm.suppress_debug_info = True

        start = time.monotonic()
        response = litellm.completion(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=self.api_key or None,
        )
        latency_ms = (time.monotonic() - start) * 1000

        choice = response.choices[0]
        usage = response.usage
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0

        # LiteLLM can provide cost info
        cost = 0.0
        try:
            cost = litellm.completion_cost(
                model=self.model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )
        except Exception:
            pass

        return LLMResponse(
            content=choice.message.content or "",
            model=self.model,
            provider="litellm",
            tokens_used=prompt_tokens + completion_tokens,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost,
            latency_ms=latency_ms,
        )

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stop: Optional[List[str]] = None,
    ) -> LLMResponse:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self._call(messages, temperature, max_tokens)

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> LLMResponse:
        return self._call(messages, temperature, max_tokens)

    def is_available(self) -> bool:
        try:
            import litellm
            litellm.suppress_debug_info = True
            litellm.completion(
                model=self.model,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=5,
                api_key=self.api_key or None,
            )
            return True
        except Exception:
            return False
