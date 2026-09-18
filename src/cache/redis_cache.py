"""Redis-backed caching with in-memory fallback."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from typing import Any, Optional

logger = logging.getLogger(__name__)


class RedisCache:
    """Redis cache with automatic in-memory fallback when Redis is unavailable."""

    def __init__(self, redis_url: str = "", default_ttl: int = 3600):
        self.redis_url = redis_url
        self.default_ttl = default_ttl
        self._client = None
        self._memory_cache: dict = {}
        self._connected = False

        if redis_url:
            self._connect()

    def _connect(self):
        try:
            import redis

            self._client = redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_timeout=5,
            )
            self._client.ping()
            self._connected = True
            logger.info("Connected to Redis: %s", self.redis_url)
        except Exception as e:
            logger.warning("Redis unavailable, using in-memory cache: %s", e)
            self._connected = False

    def get(self, key: str) -> Optional[Any]:
        """Get a cached value."""
        if self._connected and self._client:
            try:
                value = self._client.get(key)
                if value is not None:
                    return json.loads(value)
                return None
            except Exception as e:
                logger.warning("Redis get failed: %s", e)
                return self._memory_get(key)
        return self._memory_get(key)

    def set(self, key: str, value: Any, ttl: Optional[int] = None):
        """Set a cached value."""
        effective_ttl = ttl if ttl is not None else self.default_ttl

        if self._connected and self._client:
            try:
                self._client.setex(key, effective_ttl, json.dumps(value))
                return
            except Exception as e:
                logger.warning("Redis set failed: %s", e)

        self._memory_set(key, value, effective_ttl)

    def delete(self, key: str):
        """Delete a cached value."""
        if self._connected and self._client:
            try:
                self._client.delete(key)
                return
            except Exception as e:
                logger.warning("Redis delete failed, falling back to memory: %s", e)
        self._memory_cache.pop(key, None)

    def exists(self, key: str) -> bool:
        """Check if a key exists."""
        if self._connected and self._client:
            try:
                return bool(self._client.exists(key))
            except Exception as e:
                logger.warning("Redis exists failed, falling back to memory: %s", e)
        return key in self._memory_cache

    def incr(self, key: str, amount: int = 1) -> int:
        """Increment a counter."""
        if self._connected and self._client:
            try:
                return self._client.incr(key, amount)
            except Exception as e:
                logger.warning("Redis incr failed, falling back to memory: %s", e)
        current = self._memory_cache.get(key, {"value": 0, "expires": 0})
        if isinstance(current, dict):
            current = current.get("value", 0)
        new_val = int(current) + amount
        self._memory_set(key, new_val, self.default_ttl)
        return new_val

    def keys(self, pattern: str = "*") -> list:
        """Get keys matching a pattern."""
        if self._connected and self._client:
            try:
                return self._client.keys(pattern)
            except Exception as e:
                logger.warning("Redis keys failed, falling back to memory: %s", e)
        import fnmatch

        return [k for k in self._memory_cache.keys() if fnmatch.fnmatch(k, pattern)]

    def clear(self):
        """Clear all cached values."""
        if self._connected and self._client:
            try:
                self._client.flushdb()
                return
            except Exception as e:
                logger.warning("Redis clear failed, falling back to memory: %s", e)
        self._memory_cache.clear()

    def health_check(self) -> dict:
        """Check cache health."""
        if self._connected and self._client:
            try:
                self._client.ping()
                return {"status": "healthy", "backend": "redis", "url": self.redis_url}
            except Exception as e:
                return {"status": "degraded", "backend": "memory", "error": str(e)}
        return {"status": "degraded", "backend": "memory", "reason": "Redis not configured"}

    def _memory_get(self, key: str) -> Optional[Any]:
        entry = self._memory_cache.get(key)
        if entry is None:
            return None
        if isinstance(entry, dict) and "expires" in entry:
            if entry["expires"] > 0 and time.time() > entry["expires"]:
                del self._memory_cache[key]
                return None
            return entry.get("value")
        return entry

    def _memory_set(self, key: str, value: Any, ttl: int):
        expires = time.time() + ttl if ttl > 0 else 0
        self._memory_cache[key] = {"value": value, "expires": expires}

    @staticmethod
    def make_key(*parts: str) -> str:
        """Create a cache key from parts."""
        raw = ":".join(str(p) for p in parts)
        return hashlib.md5(raw.encode(), usedforsecurity=False).hexdigest()[:16]
