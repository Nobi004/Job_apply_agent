#!/usr/bin/env python3
"""DEP-008 — migrate local files to R2. Idempotent, restart-safe, verify-before-delete.

Reads Resume rows (storage_path on local disk), uploads each to its R2
object key, verifies via HEAD/size, then updates the row metadata.
Source files are deleted ONLY with --delete-source AND after verification.

Usage:
    python scripts/migrate_local_storage_to_r2.py [--dry-run] [--delete-source] [--limit N]

If the DB has no local-backed rows, exits 0 with "migration unnecessary".
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--delete-source", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    from src.db import create_session
    from src.models.resume import Resume
    from src.storage.factory import get_storage_backend

    backend_kind = __import__("os").getenv("STORAGE_BACKEND", "local")
    if backend_kind != "r2" and not args.dry_run:
        print("STORAGE_BACKEND must be 'r2' for a real migration (or use --dry-run).")
        return 2

    db = create_session()
    try:
        q = db.query(Resume).filter((Resume.storage_path.isnot(None)) & (Resume.storage_path != ""))
        if args.limit:
            q = q.limit(args.limit)
        rows = q.all()
    finally:
        pass  # session reused below

    if not rows:
        print("migration unnecessary: no rows with local storage_path.")
        db.close()
        return 0


    try:
        from src.storage.r2 import R2StorageBackend  # noqa: F401 (validates boto3 present)
    except ImportError as e:
        print(f"cannot migrate: {e}")
        db.close()
        return 2

    r2 = get_storage_backend() if not args.dry_run else None

    migrated, skipped, failed = 0, 0, 0
    try:
        for row in rows:
            storage_path = row.storage_path or ""
            # Already migrated rows carry an R2 key (no local file component).
            if storage_path.startswith("users/"):
                skipped += 1
                continue
            src = Path(storage_path)
            if not src.is_absolute():
                # Legacy rows store paths relative to repo/data dir.
                for cand in (BASE_DIR / storage_path, BASE_DIR / "data" / storage_path):
                    if cand.is_file():
                        src = cand
                        break
            if not src.is_file():
                print(f"SKIP id={row.id}: source missing: {storage_path}")
                skipped += 1
                continue
            data = src.read_bytes()
            key = f"users/{row.user_id}/resumes/{src.stem}-{_sha256(data)[:12]}"
            if args.dry_run:
                print(f"DRY id={row.id}: {src} -> {key} ({len(data)} bytes)")
                migrated += 1
                continue
            assert r2 is not None
            r2.put(key=key, data=data, content_type="application/octet-stream")
            # Verify before mutating DB or touching source.
            back = r2.get(key=key)
            if _sha256(back) != _sha256(data):
                print(f"FAIL id={row.id}: verify mismatch for {key}")
                try:
                    r2.delete(key=key)
                except Exception:
                    pass
                failed += 1
                continue
            row.storage_path = key
            db.commit()
            print(f"OK id={row.id}: -> {key}")
            migrated += 1
            if args.delete_source:
                try:
                    src.unlink()
                except OSError as e:
                    print(f"WARN id={row.id}: uploaded but source delete failed: {e}")
        print(f"done: migrated={migrated} skipped={skipped} failed={failed}")
        return 1 if failed else 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
