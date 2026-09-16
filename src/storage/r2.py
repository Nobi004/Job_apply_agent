"""DEP-007 — Cloudflare R2 backend (S3-compatible, private by default).

Credentials live in backend env only (R2_*), never reach the browser.
`client` is injectable so tests can pass a fake without network/moto.
"""

from __future__ import annotations

from typing import Any

from .base import StorageBackend, validate_key


class R2StorageBackend(StorageBackend):
    def __init__(
        self,
        *,
        account_id: str,
        access_key_id: str,
        secret_access_key: str,
        bucket: str,
        endpoint: str | None = None,
        client: Any | None = None,
    ):
        if not all([account_id, access_key_id, secret_access_key, bucket]):
            raise ValueError("R2 backend requires account_id/access_key/secret/bucket")
        self._bucket = bucket
        self._endpoint = endpoint or f"https://{account_id}.r2.cloudflarestorage.com"
        self._client = client or self._make_client(access_key_id, secret_access_key)

    def _make_client(self, access_key_id: str, secret_access_key: str) -> Any:
        try:
            import boto3  # lazy: local dev without boto3 still imports this module
        except ImportError as e:
            raise ImportError("boto3 is required for R2StorageBackend (pip install boto3)") from e
        return boto3.client(
            "s3",
            endpoint_url=self._endpoint,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
        )

    def put(self, *, key: str, data: bytes, content_type: str) -> str:
        key = validate_key(key)
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)
        return key

    def get(self, *, key: str) -> bytes:
        key = validate_key(key)
        try:
            resp = self._client.get_object(Bucket=self._bucket, Key=key)
        except Exception as e:
            if "NoSuchKey" in type(e).__name__ or "NoSuchKey" in str(e):
                raise FileNotFoundError(f"missing object: {key!r}") from e
            raise
        body = resp["Body"]
        return body.read() if hasattr(body, "read") else bytes(body)

    def delete(self, *, key: str) -> None:
        key = validate_key(key)
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def exists(self, *, key: str) -> bool:
        key = validate_key(key)
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
            return True
        except Exception:
            return False

    def generate_download_url(self, *, key: str, expires_in: int = 900) -> str:
        key = validate_key(key)
        return str(
            self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=expires_in,
            )
        )
