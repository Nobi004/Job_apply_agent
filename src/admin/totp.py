"""TOTP (RFC 6238, SHA1, 30s) — no new dependencies."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def otpauth_url(secret: str, label: str, issuer: str = "CareerOS-Admin") -> str:
    padded = secret + "=" * (-len(secret) % 8)
    _ = base64.b32decode(padded)  # validate
    return f"otpauth://totp/{issuer}:{label}?secret={secret}&issuer={issuer}&algorithm=SHA1&digits=6&period=30"


def _code(secret: str, counter: int) -> str:
    padded = secret + "=" * (-len(secret) % 8)
    key = base64.b32decode(padded)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    num = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{num % 1_000_000:06d}"


def verify(secret: str, code: str, window: int = 1) -> bool:
    code = (code or "").strip()
    if len(code) != 6 or not code.isdigit():
        return False
    now = int(time.time() // 30)
    for c in range(now - window, now + window + 1):
        if hmac.compare_digest(_code(secret, c), code):
            return True
    return False


def current_code(secret: str) -> str:
    return _code(secret, int(time.time() // 30))
