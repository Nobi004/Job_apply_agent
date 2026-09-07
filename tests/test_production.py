"""Tests for Sprint 6D: Production Hardening.

Tests Redis cache, rate limiter, security headers, circuit breaker, Sentry, metrics.
"""
import os
import tempfile
import time
from unittest.mock import MagicMock, patch

import pytest

os.environ.setdefault("LLM_PROVIDER", "ollama")
os.environ.setdefault("LLM_MODEL", "test-model")


from src.cache.redis_cache import RedisCache
from src.api.middleware.rate_limit import RateLimitMiddleware
from src.api.middleware.security import SecurityHeadersMiddleware
from src.utils.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError, circuit_breakers
from src.monitoring.sentry_setup import init_sentry, capture_exception, capture_message
from src.monitoring.metrics import MetricsCollector, metrics


# ─────────────────────────────────────────────────────
# RedisCache
# ─────────────────────────────────────────────────────

class TestRedisCache:
    def test_init_no_redis(self):
        cache = RedisCache()
        assert cache._connected is False

    def test_memory_set_get(self):
        cache = RedisCache()
        cache.set("test_key", {"data": "value"}, ttl=60)
        result = cache.get("test_key")
        assert result == {"data": "value"}

    def test_memory_get_miss(self):
        cache = RedisCache()
        assert cache.get("nonexistent") is None

    def test_memory_expiry(self):
        cache = RedisCache(default_ttl=1)
        cache.set("expire_me", "value", ttl=1)
        assert cache.get("expire_me") == "value"
        time.sleep(1.1)
        assert cache.get("expire_me") is None

    def test_memory_delete(self):
        cache = RedisCache()
        cache.set("key", "value")
        cache.delete("key")
        assert cache.get("key") is None

    def test_memory_exists(self):
        cache = RedisCache()
        cache.set("key", "value")
        assert cache.exists("key") is True
        assert cache.exists("nope") is False

    def test_memory_incr(self):
        cache = RedisCache()
        cache.set("counter", 0)
        result = cache.incr("counter")
        assert result == 1
        result = cache.incr("counter", 5)
        assert result == 6

    def test_memory_clear(self):
        cache = RedisCache()
        cache.set("a", 1)
        cache.set("b", 2)
        cache.clear()
        assert cache.get("a") is None
        assert cache.get("b") is None

    def test_memory_keys(self):
        cache = RedisCache()
        cache.set("prefix:a", 1)
        cache.set("prefix:b", 2)
        cache.set("other:c", 3)
        keys = cache.keys("prefix:*")
        assert len(keys) == 2

    def test_make_key(self):
        key = RedisCache.make_key("user", "123", "profile")
        assert isinstance(key, str)
        assert len(key) == 16

    def test_health_check_no_redis(self):
        cache = RedisCache()
        health = cache.health_check()
        assert health["backend"] == "memory"

    def test_overwrite_key(self):
        cache = RedisCache()
        cache.set("key", "v1")
        cache.set("key", "v2")
        assert cache.get("key") == "v2"

    def test_dict_value(self):
        cache = RedisCache()
        cache.set("config", {"debug": True, "version": "1.0"})
        result = cache.get("config")
        assert result["debug"] is True


# ─────────────────────────────────────────────────────
# Rate Limit Middleware
# ─────────────────────────────────────────────────────

class TestRateLimitMiddleware:
    def test_middleware_init(self):
        app = MagicMock()
        mw = RateLimitMiddleware(app, max_requests=100, window_seconds=60)
        assert mw.max_requests == 100
        assert mw.window_seconds == 60

    def test_get_usage(self):
        app = MagicMock()
        mw = RateLimitMiddleware(app, max_requests=60, window_seconds=60)
        usage = mw.get_usage("192.168.1.1")
        assert usage["max_requests"] == 60
        assert usage["remaining"] == 60

    def test_client_ip_extraction(self):
        app = MagicMock()
        mw = RateLimitMiddleware(app)
        request = MagicMock()
        request.headers = {"X-Forwarded-For": "10.0.0.1, 10.0.0.2"}
        request.client = MagicMock()
        request.client.host = "127.0.0.1"
        ip = mw._get_client_ip(request)
        assert ip == "10.0.0.1"

    def test_client_ip_no_forwarded(self):
        app = MagicMock()
        mw = RateLimitMiddleware(app)
        request = MagicMock()
        request.headers = {}
        request.client = MagicMock()
        request.client.host = "192.168.1.1"
        ip = mw._get_client_ip(request)
        assert ip == "192.168.1.1"


# ─────────────────────────────────────────────────────
# Security Headers Middleware
# ─────────────────────────────────────────────────────

class TestSecurityHeadersMiddleware:
    def test_middleware_init(self):
        app = MagicMock()
        mw = SecurityHeadersMiddleware(app)
        assert "X-Content-Type-Options" in mw.headers
        assert mw.headers["X-Frame-Options"] == "DENY"

    def test_custom_headers(self):
        app = MagicMock()
        mw = SecurityHeadersMiddleware(
            app,
            frame_options="SAMEORIGIN",
            strict_transport_security="max-age=86400",
        )
        assert mw.headers["X-Frame-Options"] == "SAMEORIGIN"
        assert mw.headers["Strict-Transport-Security"] == "max-age=86400"


# ─────────────────────────────────────────────────────
# Circuit Breaker
# ─────────────────────────────────────────────────────

class TestCircuitBreaker:
    def test_init(self):
        cb = CircuitBreaker("test", failure_threshold=3, recovery_timeout=30)
        assert cb.name == "test"
        assert cb.state.value == "closed"

    def test_successful_call(self):
        cb = CircuitBreaker("test", failure_threshold=3)
        result = cb.call(lambda: "success")
        assert result == "success"

    def test_failure_increments_count(self):
        cb = CircuitBreaker("test", failure_threshold=3)
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))
        assert cb._failure_count == 1

    def test_opens_after_threshold(self):
        cb = CircuitBreaker("test", failure_threshold=3)
        for _ in range(3):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))
        assert cb.state.value == "open"

    def test_rejects_when_open(self):
        cb = CircuitBreaker("test", failure_threshold=2)
        for _ in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))
        with pytest.raises(CircuitBreakerOpenError):
            cb.call(lambda: "should not run")

    def test_half_open_after_timeout(self):
        cb = CircuitBreaker("test", failure_threshold=2, recovery_timeout=1)
        for _ in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))
        assert cb.state.value == "open"
        time.sleep(1.1)
        assert cb.state.value == "half_open"

    def test_closes_after_success_in_half_open(self):
        cb = CircuitBreaker("test", failure_threshold=2, recovery_timeout=1, half_open_max_calls=1)
        for _ in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))
        time.sleep(1.1)
        result = cb.call(lambda: "recovered")
        assert result == "recovered"
        assert cb.state.value == "closed"

    def test_reset(self):
        cb = CircuitBreaker("test", failure_threshold=2)
        for _ in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))
        cb.reset()
        assert cb.state.value == "closed"
        assert cb._failure_count == 0

    def test_get_status(self):
        cb = CircuitBreaker("test", failure_threshold=5)
        status = cb.get_status()
        assert status["name"] == "test"
        assert status["state"] == "closed"
        assert status["failure_count"] == 0

    def test_success_resets_count(self):
        cb = CircuitBreaker("test", failure_threshold=3)
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))
        assert cb._failure_count == 1
        cb.call(lambda: "ok")
        assert cb._failure_count == 0

    def test_global_circuit_breakers(self):
        assert "llm" in circuit_breakers
        assert "scraper" in circuit_breakers
        assert "email" in circuit_breakers
        assert "database" in circuit_breakers


# ─────────────────────────────────────────────────────
# Sentry Setup
# ─────────────────────────────────────────────────────

class TestSentrySetup:
    def test_init_no_dsn(self):
        init_sentry(dsn="")  # Should not raise

    @patch.dict("sys.modules", {
        "sentry_sdk": MagicMock(),
        "sentry_sdk.integrations": MagicMock(),
        "sentry_sdk.integrations.fastapi": MagicMock(),
    })
    def test_init_with_dsn(self):
        init_sentry(dsn="https://test@sentry.io/123", environment="test")
        # Should not raise even if sentry_sdk can't be fully imported

    def test_capture_exception(self):
        error = ValueError("test error")
        # Should not raise even if sentry_sdk fails
        capture_exception(error, context={"user_id": "123"})

    def test_capture_message(self):
        # Should not raise even if sentry_sdk fails
        capture_message("test message", level="warning")


# ─────────────────────────────────────────────────────
# Metrics Collector
# ─────────────────────────────────────────────────────

class TestMetricsCollector:
    def test_init(self):
        m = MetricsCollector()
        all_metrics = m.get_all_metrics()
        assert all_metrics["counters"] == {}
        assert all_metrics["gauges"] == {}

    def test_increment(self):
        m = MetricsCollector()
        m.increment("requests")
        m.increment("requests")
        assert m.get_counter("requests") == 2

    def test_increment_with_tags(self):
        m = MetricsCollector()
        m.increment("requests", tags={"method": "GET"})
        m.increment("requests", tags={"method": "POST"})
        assert m.get_counter("requests", tags={"method": "GET"}) == 1
        assert m.get_counter("requests", tags={"method": "POST"}) == 1

    def test_decrement(self):
        m = MetricsCollector()
        m.increment("connections", value=5)
        m.decrement("connections", value=2)
        assert m.get_counter("connections") == 3

    def test_gauge(self):
        m = MetricsCollector()
        m.gauge("queue_size", 42.0)
        assert m.get_gauge("queue_size") == 42.0

    def test_histogram(self):
        m = MetricsCollector()
        for i in range(10):
            m.histogram("response_time", i * 0.1)
        stats = m.get_histogram_stats("response_time")
        assert stats["count"] == 10
        assert stats["min"] == 0.0
        assert stats["max"] == 0.9
        assert abs(stats["avg"] - 0.45) < 0.01

    def test_histogram_empty(self):
        m = MetricsCollector()
        stats = m.get_histogram_stats("empty")
        assert stats["count"] == 0

    def test_timer(self):
        m = MetricsCollector()
        m.timer_start("request")
        time.sleep(0.05)
        elapsed = m.timer_stop("request")
        assert elapsed > 0.04
        stats = m.get_histogram_stats("request")
        assert stats["count"] == 1

    def test_timer_not_started(self):
        m = MetricsCollector()
        elapsed = m.timer_stop("nonexistent")
        assert elapsed == 0.0

    def test_reset(self):
        m = MetricsCollector()
        m.increment("a")
        m.gauge("b", 1.0)
        m.histogram("c", 1.0)
        m.reset()
        assert m.get_counter("a") == 0
        assert m.get_gauge("b") is None

    def test_get_all_metrics(self):
        m = MetricsCollector()
        m.increment("requests")
        m.gauge("queue", 5)
        m.histogram("latency", 0.1)
        all_m = m.get_all_metrics()
        assert "requests" in all_m["counters"]
        assert "queue" in all_m["gauges"]

    def test_histogram_trimming(self):
        m = MetricsCollector()
        for i in range(1100):
            m.histogram("overflow", i)
        stats = m.get_histogram_stats("overflow")
        assert stats["count"] == 1000  # Trimmed to 1000

    def test_global_metrics(self):
        assert isinstance(metrics, MetricsCollector)


# ─────────────────────────────────────────────────────
# Integration
# ─────────────────────────────────────────────────────

class TestIntegration:
    def test_cache_with_circuit_breaker(self):
        cache = RedisCache()
        cb = CircuitBreaker("cache", failure_threshold=3)

        # Successful operations
        cb.call(lambda: cache.set("key", "value"))
        result = cb.call(lambda: cache.get("key"))
        assert result == "value"
        assert cb.state.value == "closed"

    def test_metrics_with_cache(self):
        m = MetricsCollector()
        cache = RedisCache()

        m.timer_start("cache_set")
        cache.set("test", "data")
        m.timer_stop("cache_set")

        m.timer_start("cache_get")
        cache.get("test")
        m.timer_stop("cache_get")

        stats = m.get_histogram_stats("cache_set")
        assert stats["count"] == 1

    def test_circuit_breaker_prevents_cascading(self):
        cb = CircuitBreaker("test", failure_threshold=2, recovery_timeout=1)
        cache = RedisCache()

        # Simulate failures
        for _ in range(2):
            with pytest.raises(ValueError):
                cb.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        # Circuit is now open — should reject
        with pytest.raises(CircuitBreakerOpenError):
            cb.call(lambda: cache.set("key", "value"))

        # After timeout, should allow half-open call
        time.sleep(1.1)
        result = cb.call(lambda: cache.get("key"))
        assert result is None
