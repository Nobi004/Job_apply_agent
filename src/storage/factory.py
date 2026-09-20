"""DEP-007 — backend selection. STORAGE_BACKEND=local|r2 (default local)."""

from __future__ import annotations

import os
from pathlib import Path

from .base import StorageBackend
from .local import LocalStorageBackend


def get_storage_backend() -> StorageBackend:
    kind = os.getenv("STORAGE_BACKEND", "local").lower()
    if kind == "local":
        from ..config import get_data_dir

        root = Path(os.getenv("LOCAL_STORAGE_ROOT", str(get_data_dir())))
        return LocalStorageBackend(root)
    if kind == "r2":
        from .r2 import R2StorageBackend

        return R2StorageBackend(
            account_id=os.getenv("R2_ACCOUNT_ID", ""),
            access_key_id=os.getenv("R2_ACCESS_KEY_ID", ""),
            secret_access_key=os.getenv("R2_SECRET_ACCESS_KEY", ""),
            bucket=os.getenv("R2_BUCKET_NAME", ""),
            endpoint=os.getenv("R2_ENDPOINT") or None,
        )
    raise ValueError(f"unknown STORAGE_BACKEND: {kind!r} (expected 'local' or 'r2')")
