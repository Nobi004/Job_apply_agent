"""Token usage tracking and budget management."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Dict, List

logger = logging.getLogger(__name__)


@dataclass
class UsageRecord:
    """Single usage record."""

    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    timestamp: str = ""


@dataclass
class DailyUsage:
    """Aggregated daily usage."""

    date: str
    total_tokens: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    requests: int = 0
    by_provider: Dict[str, float] = field(default_factory=dict)


class TokenManager:
    """Track token usage and enforce daily budget limits."""

    def __init__(
        self,
        daily_budget_usd: float = 5.0,
        data_dir: str = "data",
    ):
        self.daily_budget_usd = daily_budget_usd
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.usage_file = self.data_dir / "llm_usage.json"
        self._usage: Dict[str, DailyUsage] = self._load_usage()

    def _load_usage(self) -> Dict[str, DailyUsage]:
        if self.usage_file.exists():
            try:
                with open(self.usage_file) as f:
                    data = json.load(f)
                result = {}
                for date_str, daily in data.items():
                    result[date_str] = DailyUsage(
                        date=date_str,
                        total_tokens=daily.get("total_tokens", 0),
                        prompt_tokens=daily.get("prompt_tokens", 0),
                        completion_tokens=daily.get("completion_tokens", 0),
                        cost_usd=daily.get("cost_usd", 0.0),
                        requests=daily.get("requests", 0),
                        by_provider=daily.get("by_provider", {}),
                    )
                return result
            except Exception as e:
                logger.warning("Failed to load usage data: %s", e)
        return {}

    def _save_usage(self):
        data = {}
        for date_str, usage in self._usage.items():
            data[date_str] = {
                "total_tokens": usage.total_tokens,
                "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens,
                "cost_usd": usage.cost_usd,
                "requests": usage.requests,
                "by_provider": usage.by_provider,
            }
        with open(self.usage_file, "w") as f:
            json.dump(data, f, indent=2)

    def _today(self) -> str:
        return date.today().isoformat()

    def record_usage(
        self,
        provider: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        cost_usd: float,
    ):
        """Record token usage for a request."""
        today = self._today()
        if today not in self._usage:
            self._usage[today] = DailyUsage(date=today)

        daily = self._usage[today]
        daily.total_tokens += prompt_tokens + completion_tokens
        daily.prompt_tokens += prompt_tokens
        daily.completion_tokens += completion_tokens
        daily.cost_usd += cost_usd
        daily.requests += 1

        provider_key = f"{provider}:{model}"
        daily.by_provider[provider_key] = daily.by_provider.get(provider_key, 0.0) + cost_usd

        self._save_usage()
        logger.debug(
            "LLM usage: %s/%s — %d tokens, $%.4f",
            provider,
            model,
            prompt_tokens + completion_tokens,
            cost_usd,
        )

    def can_spend(self, estimated_cost_usd: float = 0.0) -> bool:
        """Check if we're within daily budget."""
        today = self._today()
        daily = self._usage.get(today)
        current_cost = daily.cost_usd if daily else 0.0
        return (current_cost + estimated_cost_usd) < self.daily_budget_usd

    def get_today_usage(self) -> DailyUsage:
        """Get today's usage summary."""
        today = self._today()
        return self._usage.get(today, DailyUsage(date=today))

    def get_usage_history(self, days: int = 30) -> List[DailyUsage]:
        """Get usage history for the last N days."""
        sorted_dates = sorted(self._usage.keys(), reverse=True)[:days]
        return [self._usage[d] for d in sorted_dates]

    def get_total_cost(self, days: int = 30) -> float:
        """Get total cost over N days."""
        return sum(u.cost_usd for u in self.get_usage_history(days))

    def reset_daily(self):
        """Reset today's usage (admin function)."""
        today = self._today()
        if today in self._usage:
            del self._usage[today]
            self._save_usage()

    def set_budget(self, budget_usd: float):
        """Update daily budget."""
        self.daily_budget_usd = budget_usd
        logger.info("Daily LLM budget set to $%.2f", budget_usd)
