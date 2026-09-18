"""Redis-backed rate limiting with in-memory fallback."""

from __future__ import annotations

import logging
import time
from typing import Optional

logger = logging.getLogger(__name__)


class RateLimiter:
    """Redis-backed sliding window rate limiter with in-memory fallback.

    Uses Redis sorted sets for atomic sliding window counting.
    Falls back to in-memory dict when Redis is unavailable.
    """

    def __init__(self, redis_client=None, max_requests: int = 100, window_seconds: int = 60):
        self._redis = redis_client
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._memory_store: dict = {}

    def _get_client_ip(self, forwarded: Optional[str], client_host: Optional[str]) -> str:
        import os

        # Only trust X-Forwarded-For behind an explicit trusted proxy (prevents
        # IP spoofing to evade rate limits + poison audit logs).
        if forwarded and os.getenv("TRUST_PROXY", "false").lower() == "true":
            return forwarded.split(",")[0].strip()
        return client_host or "unknown"

    def is_rate_limited(self, key: str) -> tuple[bool, int]:
        """Check if key is rate limited.

        Counts the current request (check-and-record). Used by the global
        middleware, which never calls record_attempt itself.

        Returns:
            (is_limited, retry_after_seconds)
        """
        if self._redis:
            try:
                return self._redis_check(key)
            except Exception as e:
                logger.warning("Redis rate limit check failed, falling back to memory: %s", e)
        return self._memory_check(key)

    def would_limit(self, key: str) -> tuple[bool, int]:
        """Pure check without recording (pairs with explicit record_attempt).

        Login/register flows record attempts explicitly on specific outcomes,
        so a counting check would double-count them and halve the configured
        limit (and would 429 before account lockout can ever engage).
        """
        if self._redis:
            try:
                return self._would_limit_redis(key)
            except Exception as e:
                logger.warning("Redis rate limit check failed, falling back to memory: %s", e)
        return self._would_limit_memory(key)

    def _would_limit_redis(self, key: str) -> tuple[bool, int]:
        """Redis sliding-window read without recording."""
        now = time.time()
        cutoff = now - self.window_seconds
        pipe = self._redis.pipeline()
        pipe.zremrangebyscore(key, 0, cutoff)
        pipe.zcard(key)
        results = pipe.execute()
        count = results[1]
        if count >= self.max_requests:
            oldest = self._redis.zrange(key, 0, 0, withscores=True)
            retry_after = int(oldest[0][1] + self.window_seconds - now) + 1 if oldest else self.window_seconds
            return True, max(1, retry_after)
        return False, 0

    def _would_limit_memory(self, key: str) -> tuple[bool, int]:
        """In-memory sliding-window read without recording."""
        now = time.time()
        cutoff = now - self.window_seconds
        entries = [t for t in self._memory_store.get(key, []) if t > cutoff]
        if len(entries) >= self.max_requests:
            retry_after = int(entries[0] + self.window_seconds - now) + 1
            return True, max(1, retry_after)
        return False, 0

    def _redis_check(self, key: str) -> tuple[bool, int]:
        """Redis sorted-set sliding window."""
        now = time.time()
        cutoff = now - self.window_seconds
        pipe = self._redis.pipeline()
        pipe.zremrangebyscore(key, 0, cutoff)
        pipe.zadd(key, {str(now): now})
        pipe.zcard(key)
        pipe.expire(key, self.window_seconds)
        results = pipe.execute()
        count = results[2]

        if count > self.max_requests:
            # Get oldest entry to calculate retry-after
            oldest = self._redis.zrange(key, 0, 0, withscores=True)
            if oldest:
                retry_after = int(oldest[0][1] + self.window_seconds - now) + 1
            else:
                retry_after = self.window_seconds
            # Remove the entry we just added since we're rejecting
            self._redis.zrem(key, str(now))
            return True, max(1, retry_after)
        return False, 0

    def _memory_check(self, key: str) -> tuple[bool, int]:
        """In-memory sliding window fallback."""
        now = time.time()
        cutoff = now - self.window_seconds
        entries = self._memory_store.get(key, [])
        entries = [t for t in entries if t > cutoff]

        if len(entries) >= self.max_requests:
            retry_after = int(entries[0] + self.window_seconds - now) + 1
            return True, max(1, retry_after)

        entries.append(now)
        self._memory_store[key] = entries
        return False, 0

    def record_attempt(self, key: str):
        """Record an attempt (for brute-force tracking)."""
        if self._redis:
            try:
                now = time.time()
                self._redis.zadd(key, {str(now): now})
                self._redis.expire(key, self.window_seconds)
                return
            except Exception:
                pass
        # Memory fallback
        now = time.time()
        entries = self._memory_store.get(key, [])
        entries.append(now)
        self._memory_store[key] = entries

    def count_attempts(self, key: str) -> int:
        """Count attempts in the current window."""
        if self._redis:
            try:
                cutoff = time.time() - self.window_seconds
                self._redis.zremrangebyscore(key, 0, cutoff)
                return self._redis.zcard(key)  # type: ignore[no-any-return]
            except Exception:
                pass
        # Memory fallback
        now = time.time()
        cutoff = now - self.window_seconds
        entries = self._memory_store.get(key, [])
        return len([t for t in entries if t > cutoff])

    def clear(self, key: str):
        """Clear all attempts for a key (e.g., on successful login)."""
        if self._redis:
            try:
                self._redis.delete(key)
                return
            except Exception:
                pass
        self._memory_store.pop(key, None)

    def get_retry_after(self, key: str) -> int:
        """Get seconds until the oldest entry expires from the window."""
        if self._redis:
            try:
                oldest = self._redis.zrange(key, 0, 0, withscores=True)
                if oldest:
                    return max(1, int(oldest[0][1] + self.window_seconds - time.time()) + 1)
            except Exception:
                pass
        # Memory fallback
        entries = self._memory_store.get(key, [])
        if entries:
            return max(1, int(entries[0] + self.window_seconds - time.time()) + 1)
        return self.window_seconds
