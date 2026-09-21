"""DEP-007 — StorageBackend interface + key builder."""

from __future__ import annotations

import re
import uuid
from abc import ABC, abstractmethod

_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-/]*$")
_MAX_KEY_LEN = 512


def validate_key(key: str) -> str:
    """Reject traversal / absolute / empty keys before any backend touches disk/S3."""
    if not key or len(key) > _MAX_KEY_LEN:
        raise ValueError("invalid storage key: empty or too long")
    if key.startswith("/") or ".." in key.split("/"):
        raise ValueError(f"invalid storage key (traversal): {key!r}")
    if not _KEY_RE.match(key):
        raise ValueError(f"invalid storage key (charset): {key!r}")
    return key


def build_object_key(kind: str, user_id: int, leaf: str, application_id: int | None = None) -> str:
    """Structured private keys. kind: 'resumes' | 'cover-letters' | 'documents'.

    Layout:
      users/{uid}/resumes/{uuid}
      users/{uid}/applications/{app_id}/resume/{uuid}
      users/{uid}/applications/{app_id}/cover-letter/{uuid}
    """
    if user_id <= 0:
        raise ValueError("user_id must be positive")
    token = leaf if leaf else uuid.uuid4().hex
    if kind == "resumes":
        return f"users/{user_id}/resumes/{token}"
    if kind == "cover-letters" and application_id is not None:
        return f"users/{user_id}/applications/{application_id}/cover-letter/{token}"
    if kind == "documents" and application_id is not None:
        return f"users/{user_id}/applications/{application_id}/resume/{token}"
    raise ValueError(f"unsupported kind/application combo: {kind!r} app={application_id!r}")


class StorageBackend(ABC):
    """Private-by-default object store. PG holds metadata; backend holds bytes."""

    @abstractmethod
    def put(self, *, key: str, data: bytes, content_type: str) -> str:
        """Store bytes, return the canonical key. Overwrite is idempotent."""

    @abstractmethod
    def get(self, *, key: str) -> bytes:
        """Return bytes; raise FileNotFoundError if missing."""

    @abstractmethod
    def delete(self, *, key: str) -> None:
        """Delete; missing key is a no-op (idempotent)."""

    @abstractmethod
    def exists(self, *, key: str) -> bool:
        """True if object present."""

    @abstractmethod
    def generate_download_url(self, *, key: str, expires_in: int = 900) -> str:
        """Short-lived read URL. Never a permanent credential."""
