"""Safe export helpers — formula injection defense (DATA-03).

Normalization runs BEFORE the formula check so control characters cannot
smuggle a leading trigger past the guard (e.g. "\\x00=1+1").
"""

from __future__ import annotations

import csv
import io
import json

FORMULA_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")


def _normalize(value) -> str:
    if value is None:
        return ""
    s = str(value)
    # Strip NUL and other Cc controls except \n (csv module handles quoting).
    s = s.replace("\x00", "")
    s = "".join(ch for ch in s if ch == "\n" or not (ord(ch) < 32 and ch not in ("\t",)))
    return s


def safe_cell(value):
    s = _normalize(value)
    if s[:1] in ("=", "+", "-", "@") or s[:1] in ("\t", "\r"):
        return "'" + s
    return s


def csv_text(header: list, rows: list[list]) -> str:
    """Correctly escaped CSV using the csv module (QUOTE_MINIMAL)."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, quoting=csv.QUOTE_MINIMAL, doublequote=True, lineterminator="\n")
    writer.writerow([safe_cell(c) for c in header])
    for r in rows:
        writer.writerow([safe_cell(c) for c in r])
    return buf.getvalue().rstrip("\n")


def json_rows(columns: list[str], rows: list[list]) -> str:
    """Typed JSON: native values preserved, named columns included."""
    return json.dumps({"columns": list(columns), "rows": [list(r) for r in rows]}, default=str)
