# PR #5 hardening — worker implementation plan

Approved bounded design (user said yes). Branch: `feature/resume-library` @ `356bf69`.
All changes in `src/api/routes/resumes.py` + `tests/test_resumes.py`. No frontend changes.
TDD: tests below are written to FAIL against current code (missing `_read_limited`,
lax confirm schema). Implement after adding them.

## 1. New tests (append to tests/test_resumes.py, before test_oversize_and_bad_type_rejected)

```python
def test_read_limited_rejects_oversize_without_full_load():
    from src.api.routes.resumes import MAX_BYTES, _TooLarge, _read_limited

    chunk = 1024 * 1024
    pulled = {"n": 0}
    remaining = {"n": MAX_BYTES + 3 * chunk}

    class CountingStream:
        def read(self, n=-1):
            if remaining["n"] <= 0:
                return b""
            size = min(n if n and n > 0 else remaining["n"], remaining["n"])
            remaining["n"] -= size
            pulled["n"] += size
            return b"z" * size

    try:
        _read_limited(CountingStream(), MAX_BYTES)
        raise AssertionError("expected _TooLarge")
    except _TooLarge:
        pass
    assert pulled["n"] <= MAX_BYTES + chunk


def test_upload_commit_failure_leaves_no_file(authed_client, monkeypatch, tmp_path):
    from pathlib import Path

    from sqlalchemy.orm import Session

    from src.db import create_session
    from src.models.resume import Resume
    from src.models.user import User

    db = create_session()
    try:
        user = db.query(User).filter_by(email="resume@example.com").first()
        user_dir = Path(f"data/resumes/{user.id}")
        before_files = set(user_dir.glob("*")) if user_dir.exists() else set()
        before_rows = db.query(Resume).filter_by(user_id=user.id).count()
    finally:
        db.close()

    orig_commit = Session.commit
    calls = {"n": 0}

    def flaky_commit(self):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")
        return orig_commit(self)

    monkeypatch.setattr(Session, "commit", flaky_commit)
    try:
        authed_client.post(
            "/resumes",
            files={"file": ("r.txt", b"Jane Doe\nSkills: Python", "text/plain")},
            data={"label": "X", "role_tag": "backend"},
            headers=authed_client.auth_headers,
        )
        raise AssertionError("expected RuntimeError")
    except RuntimeError:
        pass

    db = create_session()
    try:
        user = db.query(User).filter_by(email="resume@example.com").first()
        user_dir = Path(f"data/resumes/{user.id}")
        after_files = set(user_dir.glob("*")) if user_dir.exists() else set()
        after_rows = db.query(Resume).filter_by(user_id=user.id).count()
    finally:
        db.close()
    assert after_files == before_files
    assert after_rows == before_rows


def test_delete_removes_row_and_file(authed_client):
    from pathlib import Path

    from src.db import create_session
    from src.models.resume import Resume
    from src.models.user import User

    rid = _upload_txt(authed_client, b"Jane Doe\njane@example.com\nSkills: Python, SQL, Go")
    db = create_session()
    try:
        user = db.query(User).filter_by(email="resume@example.com").first()
        row = db.query(Resume).filter_by(id=rid, user_id=user.id).first()
        stored = Path(row.storage_path)
    finally:
        db.close()
    assert stored.exists()
    r = authed_client.delete(f"/resumes/{rid}", headers=authed_client.auth_headers)
    assert r.status_code == 204
    assert not stored.exists()
    assert authed_client.get(f"/resumes/{rid}", headers=authed_client.auth_headers).status_code == 404


def test_confirm_rejects_bad_selection_type(authed_client):
    rid = _upload_txt(authed_client, b"Jane Doe\njane@example.com\nSkills: Python, SQL, Go")
    bad_flag = authed_client.post(
        f"/resumes/{rid}/confirm",
        json={"fields": {"import_summary": "yes"}, "mark_primary": False},
        headers=authed_client.auth_headers,
    )
    assert bad_flag.status_code == 422
    bad_list = authed_client.post(
        f"/resumes/{rid}/confirm",
        json={"fields": {"skills": "Python"}, "mark_primary": False},
        headers=authed_client.auth_headers,
    )
    assert bad_list.status_code == 422
```

Note: `io` and `pytest` are already imported in the test file. `TestClient` uses
`raise_server_exceptions=True`, so the RuntimeError propagates — the test asserts on that.

## 2. Bounded upload read (src/api/routes/resumes.py)

Add module-level (near MAX_BYTES):

```python
class _TooLarge(Exception):
    """Raised when a streamed upload exceeds the size cap."""


def _read_limited(spooled, limit: int, chunk: int = 1024 * 1024) -> bytes:
    """Read a binary stream in chunks, aborting once `limit` is exceeded."""
    parts: List[bytes] = []
    total = 0
    while True:
        piece = spooled.read(chunk)
        if not piece:
            break
        total += len(piece)
        if total > limit:
            raise _TooLarge()
        parts.append(piece)
    return b"".join(parts)
```

In `upload_resume`, replace `raw = file.file.read()` with:

```python
    try:
        raw = _read_limited(file.file, MAX_BYTES)
    except _TooLarge:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB limit")
```

Delete the now-redundant `if len(raw) > MAX_BYTES:` block.

## 3. Failure-safe lifecycle (same file)

Add `import logging` + `logger = logging.getLogger(__name__)` at module top.

Upload: replace direct write + parse + commit with:

```python
    ext = "." + (file.filename or "bin").rsplit(".", 1)[-1].lower()
    user_dir = DATA_ROOT / str(current_user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = user_dir / f"{uuid.uuid4().hex}{ext}.tmp"
    final_path = user_dir / f"{uuid.uuid4().hex}{ext}"
    tmp_path.write_bytes(raw)
    try:
        parsed = _parse_best_effort(text)
        resume = Resume(
            user_id=current_user.id,
            label=label,
            role_tag=role_tag,
            original_filename=file.filename,
            mime=file.content_type,
            storage_path=str(final_path),
            sha256=digest,
            parsed_json=parsed,
            parse_source=parsed.get("parse_source", "local"),
        )
        db.add(resume)
        db.commit()
        os.replace(tmp_path, final_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    db.refresh(resume)
```

Keep the existing dedup early-return before the tmp write (unchanged).

Delete: replace body after `_get_owned` with DB-first ordering:

```python
    storage = resume.storage_path
    db.delete(resume)
    db.commit()
    try:
        Path(storage).unlink(missing_ok=True)
    except OSError:
        logger.warning("resume file could not be removed after row delete: %s", storage)
    return None
```

## 4. Explicit confirm schema (same file)

Replace `ConfirmRequest` with:

```python
class ResumeImportSelection(BaseModel):
    """Explicit per-section import selection for confirm-import."""

    skills: List[str] = []
    experience: List[Dict[str, Any]] = []
    education: List[Dict[str, Any]] = []
    projects: List[Dict[str, Any]] = []
    import_summary: bool = False


class ConfirmRequest(BaseModel):
    """Fields from the parsed preview the user confirmed for import."""

    fields: ResumeImportSelection = ResumeImportSelection()
    mark_primary: bool = False
```

Handler updates in `confirm_import`:
- `skills = [s for s in data.fields.skills if isinstance(s, str) and s.strip()]`
- `items = [i for i in getattr(data.fields, key) if isinstance(i, dict)]` for the
  experience/education/projects loop (keep `isinstance` guards — defense in depth).
- `if data.fields.import_summary and summary:`

Existing `test_confirm_merges_only_listed_fields` payload
(`{"skills": ["Python"]}`) stays valid under the new model — no change needed.

## 5. Verify + ship

- `python -m pytest tests/test_resumes.py -q` (CI-like env: mask `POSTGRES_PASSWORD`
  line in local `.env` during the run, restore after; export test Google/Telegram vars).
  Expect 17 passed (13 existing + 4 new).
- `python -m ruff check src/`, `ruff format --check src/`,
  `mypy src/ --ignore-missing-imports`, `bandit -r src/ --severity-level medium`.
- Commit: `fix(resume): bounded upload, failure-safe storage lifecycle, explicit import schema`.
- Push `origin feature/resume-library` (regular push, no rebase involved).
- Report CI result on PR #5.
