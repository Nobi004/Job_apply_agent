"""DEP-007 — local filesystem backend (dev/tests/offline)."""

from __future__ import annotations

from pathlib import Path

from .base import StorageBackend, validate_key


class LocalStorageBackend(StorageBackend):
    def __init__(self, root: str | Path):
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        key = validate_key(key)
        # resolve + containment check: belt and suspenders with validate_key
        p = (self._root / key).resolve()
        if p != self._root and self._root not in p.parents:
            raise ValueError(f"key escapes storage root: {key!r}")
        return p

    def put(self, *, key: str, data: bytes, content_type: str) -> str:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(p)
        return key

    def get(self, *, key: str) -> bytes:
        p = self._path(key)
        if not p.is_file():
            raise FileNotFoundError(f"missing object: {key!r}")
        return p.read_bytes()

    def delete(self, *, key: str) -> None:
        p = self._path(key)
        try:
            p.unlink()
        except FileNotFoundError:
            pass

    def exists(self, *, key: str) -> bool:
        return self._path(key).is_file()

    def generate_download_url(self, *, key: str, expires_in: int = 900) -> str:
        # Local dev has no signer; return the absolute path so callers/tests
        # can read it directly. Prod (R2) returns a presigned HTTPS URL.
        return str(self._path(key))
