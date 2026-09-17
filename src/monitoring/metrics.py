"""Prometheus-style metrics collector."""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class MetricsCollector:
    """In-memory metrics collector for application monitoring."""

    def __init__(self):
        self._counters: Dict[str, int] = defaultdict(int)
        self._gauges: Dict[str, float] = {}
        self._histograms: Dict[str, list] = defaultdict(list)
        self._timers: Dict[str, float] = {}

    def increment(self, name: str, value: int = 1, tags: Optional[Dict[str, str]] = None):
        """Increment a counter."""
        key = self._make_key(name, tags)
        self._counters[key] += value

    def decrement(self, name: str, value: int = 1, tags: Optional[Dict[str, str]] = None):
        """Decrement a counter."""
        key = self._make_key(name, tags)
        self._counters[key] -= value

    def gauge(self, name: str, value: float, tags: Optional[Dict[str, str]] = None):
        """Set a gauge value."""
        key = self._make_key(name, tags)
        self._gauges[key] = value

    def histogram(self, name: str, value: float, tags: Optional[Dict[str, str]] = None):
        """Record a histogram value."""
        key = self._make_key(name, tags)
        self._histograms[key].append(value)
        # Keep only last 1000 values
        if len(self._histograms[key]) > 1000:
            self._histograms[key] = self._histograms[key][-1000:]

    def timer_start(self, name: str, tags: Optional[Dict[str, str]] = None):
        """Start a timer."""
        key = self._make_key(name, tags)
        self._timers[key] = time.monotonic()

    def timer_stop(self, name: str, tags: Optional[Dict[str, str]] = None) -> float:
        """Stop a timer and record the elapsed time in seconds."""
        key = self._make_key(name, tags)
        start = self._timers.pop(key, None)
        if start is None:
            return 0.0
        elapsed = time.monotonic() - start
        self.histogram(name, elapsed, tags)
        return elapsed

    def get_counter(self, name: str, tags: Optional[Dict[str, str]] = None) -> int:
        key = self._make_key(name, tags)
        return self._counters.get(key, 0)

    def get_gauge(self, name: str, tags: Optional[Dict[str, str]] = None) -> Optional[float]:
        key = self._make_key(name, tags)
        return self._gauges.get(key)

    def get_histogram_stats(self, name: str, tags: Optional[Dict[str, str]] = None) -> Dict[str, float]:
        key = self._make_key(name, tags)
        values = self._histograms.get(key, [])
        if not values:
            return {"count": 0, "min": 0, "max": 0, "avg": 0, "p50": 0, "p95": 0, "p99": 0}

        sorted_vals = sorted(values)
        n = len(sorted_vals)
        return {
            "count": n,
            "min": sorted_vals[0],
            "max": sorted_vals[-1],
            "avg": sum(sorted_vals) / n,
            "p50": sorted_vals[n // 2],
            "p95": sorted_vals[int(n * 0.95)] if n > 1 else sorted_vals[-1],
            "p99": sorted_vals[int(n * 0.99)] if n > 1 else sorted_vals[-1],
        }

    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all collected metrics."""
        return {
            "counters": dict(self._counters),
            "gauges": dict(self._gauges),
            "histograms": {k: self.get_histogram_stats(k.split("|")[0]) for k in self._histograms},
        }

    def snapshot(self) -> Dict[str, Any]:
        """Alias for get_all_metrics (used by /metrics)."""
        return self.get_all_metrics()

    def reset(self):
        """Reset all metrics."""
        self._counters.clear()
        self._gauges.clear()
        self._histograms.clear()
        self._timers.clear()

    @staticmethod
    def _make_key(name: str, tags: Optional[Dict[str, str]] = None) -> str:
        if tags:
            tag_str = "|".join(f"{k}={v}" for k, v in sorted(tags.items()))
            return f"{name}|{tag_str}"
        return name


# Global metrics instance
metrics = MetricsCollector()


def get_collector() -> MetricsCollector:
    return metrics
