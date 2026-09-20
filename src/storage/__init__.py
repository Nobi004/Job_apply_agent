"""DEP-007 — storage abstraction: local dev/tests + Cloudflare R2 prod.

Routes must import only this package (never boto3/R2 directly).
"""

from .base import StorageBackend, build_object_key
from .factory import get_storage_backend
from .local import LocalStorageBackend

__all__ = ["StorageBackend", "build_object_key", "get_storage_backend", "LocalStorageBackend"]
