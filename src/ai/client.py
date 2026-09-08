"""Abstract LLM client interface."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Response from an LLM call."""

    content: str
    model: str
    provider: str
    tokens_used: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    cached: bool = False
    latency_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseLLMClient(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stop: Optional[List[str]] = None,
    ) -> LLMResponse:
        """Generate a completion.

        Args:
            prompt: User prompt text.
            system: System instruction (optional).
            temperature: Sampling temperature (0-1).
            max_tokens: Maximum tokens to generate.
            stop: Stop sequences.

        Returns:
            LLMResponse with generated content.
        """
        ...

    @abstractmethod
    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> LLMResponse:
        """Multi-turn chat completion.

        Args:
            messages: List of {"role": "user"|"assistant"|"system", "content": "..."}.
            temperature: Sampling temperature.
            max_tokens: Maximum tokens to generate.

        Returns:
            LLMResponse with generated content.
        """
        ...

    @abstractmethod
    def is_available(self) -> bool:
        """Check if the provider is configured and reachable."""
        ...


class LLMClient:
    """Main LLM client with caching, token tracking, and fallback."""

    def __init__(
        self,
        provider: BaseLLMClient,
        cache: Optional[Any] = None,
        token_manager: Optional[Any] = None,
    ):
        self.provider = provider
        self.cache = cache
        self.token_manager = token_manager

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        use_cache: bool = True,
        cache_ttl: int = 3600,
    ) -> LLMResponse:
        """Generate with caching and token tracking."""
        # Check cache
        if use_cache and self.cache:
            cached = self.cache.get(prompt, system)
            if cached:
                logger.debug("Cache hit for prompt (first 50 chars): %s...", prompt[:50])
                return LLMResponse(
                    content=cached,
                    model=self.provider.__class__.__name__,
                    provider=self.provider.__class__.__name__,
                    cached=True,
                )

        # Check budget
        if self.token_manager and not self.token_manager.can_spend():
            raise ValueError("Daily LLM budget exceeded. Try again tomorrow.")

        # Generate
        response = self.provider.generate(
            prompt=prompt,
            system=system,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        # Track tokens
        if self.token_manager:
            self.token_manager.record_usage(
                provider=response.provider,
                model=response.model,
                prompt_tokens=response.prompt_tokens,
                completion_tokens=response.completion_tokens,
                cost_usd=response.cost_usd,
            )

        # Cache result
        if use_cache and self.cache and response.content:
            self.cache.set(prompt, response.content, ttl=cache_ttl, system=system)

        return response

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> LLMResponse:
        """Multi-turn chat."""
        if self.token_manager and not self.token_manager.can_spend():
            raise ValueError("Daily LLM budget exceeded.")

        response = self.provider.chat(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        if self.token_manager:
            self.token_manager.record_usage(
                provider=response.provider,
                model=response.model,
                prompt_tokens=response.prompt_tokens,
                completion_tokens=response.completion_tokens,
                cost_usd=response.cost_usd,
            )

        return response

    def is_available(self) -> bool:
        """Check if provider is available."""
        return self.provider.is_available()
