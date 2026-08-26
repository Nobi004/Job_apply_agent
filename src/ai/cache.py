"""SQLite-based prompt/response cache."""
from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import time
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class PromptCache:
    """Cache LLM prompt/response pairs in SQLite to avoid redundant calls."""

    def __init__(self, db_path: str = "data/llm_cache.db", ttl: int = 3600):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS llm_cache (
                    cache_key TEXT PRIMARY KEY,
                    prompt_hash TEXT NOT NULL,
                    system_hash TEXT,
                    response TEXT NOT NULL,
                    model TEXT,
                    created_at REAL NOT NULL,
                    hits INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_prompt_hash
                ON llm_cache(prompt_hash)
            """)
            conn.commit()

    @staticmethod
    def _hash_text(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]

    def _make_key(self, prompt: str, system: Optional[str] = None) -> str:
        prompt_hash = self._hash_text(prompt)
        system_hash = self._hash_text(system) if system else ""
        return f"{prompt_hash}:{system_hash}"

    def get(self, prompt: str, system: Optional[str] = None) -> Optional[str]:
        """Get cached response if available and not expired."""
        key = self._make_key(prompt, system)

        with sqlite3.connect(str(self.db_path)) as conn:
            row = conn.execute(
                "SELECT response, created_at, hits FROM llm_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()

            if row is None:
                return None

            response, created_at, hits = row
            if (time.time() - created_at) > self.ttl:
                conn.execute("DELETE FROM llm_cache WHERE cache_key = ?", (key,))
                conn.commit()
                return None

            conn.execute(
                "UPDATE llm_cache SET hits = hits + 1 WHERE cache_key = ?",
                (key,),
            )
            conn.commit()

        return response

    def set(
        self,
        prompt: str,
        response: str,
        ttl: Optional[int] = None,
        system: Optional[str] = None,
        model: Optional[str] = None,
    ):
        """Cache a prompt/response pair."""
        key = self._make_key(prompt, system)
        effective_ttl = ttl if ttl is not None else self.ttl

        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO llm_cache
                    (cache_key, prompt_hash, system_hash, response, model, created_at, hits)
                VALUES (?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    key,
                    self._hash_text(prompt),
                    self._hash_text(system) if system else None,
                    response,
                    model,
                    time.time(),
                ),
            )
            conn.commit()

        logger.debug("Cached response for prompt (first 50 chars): %s...", prompt[:50])

    def invalidate(self, prompt: str, system: Optional[str] = None):
        """Remove a specific cached entry."""
        key = self._make_key(prompt, system)
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute("DELETE FROM llm_cache WHERE cache_key = ?", (key,))
            conn.commit()

    def clear_expired(self):
        """Remove all expired entries."""
        cutoff = time.time() - self.ttl
        with sqlite3.connect(str(self.db_path)) as conn:
            result = conn.execute(
                "DELETE FROM llm_cache WHERE created_at < ?", (cutoff,)
            )
            conn.commit()
            return result.rowcount

    def clear_all(self):
        """Clear entire cache."""
        with sqlite3.connect(str(self.db_path)) as conn:
            conn.execute("DELETE FROM llm_cache")
            conn.commit()

    def stats(self) -> dict:
        """Get cache statistics."""
        with sqlite3.connect(str(self.db_path)) as conn:
            total = conn.execute("SELECT COUNT(*) FROM llm_cache").fetchone()[0]
            total_hits = conn.execute("SELECT COALESCE(SUM(hits), 0) FROM llm_cache").fetchone()[0]
            expired = conn.execute(
                "SELECT COUNT(*) FROM llm_cache WHERE created_at < ?",
                (time.time() - self.ttl,),
            ).fetchone()[0]
        return {
            "total_entries": total,
            "expired_pending_removal": expired,
            "total_hits": total_hits,
        }
