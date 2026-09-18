"""Safe export helpers — formula injection defense (DATA-03)."""

from __future__ import annotations


def safe_cell(value):
    if value is None:
        return ""
    s = str(value)
    if s and s[0] in ("=", "+", "-", "@"):
        return "'" + s
    return s.replace("\x00", "")
