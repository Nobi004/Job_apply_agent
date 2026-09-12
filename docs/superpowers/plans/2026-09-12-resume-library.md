# Resume Library Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let users upload multiple role-targeted resumes that auto-fill their profile (after human confirm), score any resume against any job, and attach the right resume per application.

**Architecture:** New `resumes` table + upload pipeline (multipart, validated, deduped) feeding a two-engine parser (cloud LLM, local regex fallback); confirm-import merges through the existing `EvidenceStore`; ATS checks reuse the existing scanner; per-application choice recorded on document rows. Single PR, additive migration only.

**Tech Stack:** FastAPI + SQLAlchemy 2.x + Alembic + PostgreSQL, python-docx (present), pypdf (new pin), existing LLM client + prompt loader, Next.js 14 frontend.

**Spec:** `docs/superpowers/specs/2026-09-12-resume-library-design.md` — executors read both; on conflict the spec wins.

## Global Constraints

- Branch `feature/resume-library` (base: tip of the auth work if unmerged, else `develop`); Conventional Commits (`feat(resume): ...`); no direct pushes.
- `VERSION` stays `"0.2.0"`; CHANGELOG entries under `[Unreleased]` only.
- Terminal state is merge into `develop`. No `develop` → `main` merge and no tags (owner does both).
- Each phase ends green: `ruff check src/`, `ruff format --check src/`, `mypy src/ --ignore-missing-imports --no-error-summary`, `bandit -r src/ -c pyproject.toml --severity-level medium`, full `pytest tests/`, fresh-PostgreSQL migration gate.
- Tests set `TESTING=true` via `tests/conftest.py`; fixture users need `email_verified_at` set (verified-users-only endpoints); never assert 429.
- Never log or return file contents beyond the parsed preview; strip token/key patterns from stored parsed output.

---

## File Structure

New files and what each owns:
- `alembic/versions/<id>_resume_library.py` — `resumes` table + `application_documents.source_resume_id`; down_revision is whatever single head `alembic heads` shows at implementation time.
- `src/models/resume.py` — `Resume` model mirroring the migration exactly.
- `src/resume/__init__.py`, `src/resume/extraction.py` — text extraction per type (pdf/docx/txt) + magic-byte validation.
- `src/resume/parser.py` — `parse_resume_text(text, filename)` returning the parsed dict + `parse_source`; LLM path first, regex fallback.
- `src/api/routes/resumes.py` — upload/list/get/delete/set-primary/confirm-import endpoints + picker support data.
- `src/api/routes/ats.py` — add `POST /ats/check` (modify existing file).
- `tests/test_resumes.py` — migration, upload, parse, merge, ATS, abuse tests.
- `frontend/src/app/(dashboard)/resumes/page.tsx` — library UI (upload, list, primary badge).
- `frontend/src/app/(dashboard)/resumes/[id]/page.tsx` — detail: parsed preview, confirm-import diff, ATS panel.

Modified files:
- `src/api/routes/applications.py` — accept optional `resume_id` on create/generate paths; record `source_resume_id`.
- `frontend/src/app/(dashboard)/applications/[id]/page.tsx` — resume picker (defaults to primary).
- `frontend/src/lib/api.ts` — resume callers (raw `fetch` with `FormData` for upload; `apiFetch` forces JSON content type and cannot do multipart).
- `requirements.txt` — `pypdf` pin only (resolve exact version via `pip index versions pypdf` first).
- `CHANGELOG.md` — `[Unreleased]` entries.

---

### Task 1: Migration + model

**Files:**
- Create: `alembic/versions/<id>_resume_library.py` (generate id via `alembic revision -m "resume library"`)
- Create: `src/models/resume.py`
- Test: `tests/test_resumes.py`

**Interfaces:**
- Consumes: current single head from `alembic heads` (use as down_revision).
- Produces: `resumes` table + `Resume` model with fields: id, user_id FK users.id CASCADE NOT NULL indexed, label, role_tag, original_filename, mime, storage_path, sha256 indexed, parsed_json nullable JSON, parse_source String(10) default `pending`, ats_last_score nullable Float, ats_checked_at nullable, is_primary Boolean default False, created_at, updated_at; `application_documents.source_resume_id` nullable FK→resumes.id.

- [ ] **Step 1: Write the failing test**

```python
def test_resume_tables_exist(db_engine):
    from alembic.config import Config
    from alembic import command
    import sqlalchemy as sa
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", "sqlite:///file::memory:?cache=shared")
    command.upgrade(cfg, "head")
    names = set(sa.inspect(db_engine).get_table_names())
    assert "resumes" in names
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_resumes.py::test_resume_tables_exist -v`
Expected: FAIL (no such table / no such revision).

- [ ] **Step 3: Write the migration**

```bash
alembic revision -m "resume library"
```

Migration `upgrade()`: `op.create_table("resumes", ...)` per the fields above + indexes `ix_resumes_user_id`, `ix_resumes_sha256`; `op.add_column("application_documents", sa.Column("source_resume_id", sa.Integer(), nullable=True))` + FK `fk_application_documents_source_resume_id` → resumes.id ondelete SET NULL. Mirror-image `downgrade()`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_resumes.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add alembic/versions/<id>_resume_library.py src/models/resume.py tests/test_resumes.py
git commit -m "feat(resume): library tables migration"
```

### Task 2: Text extraction + parser engines

**Files:**
- Create: `src/resume/__init__.py` (empty), `src/resume/extraction.py`
- Create: `src/resume/parser.py`
- Test: `tests/test_resumes.py` (append)

**Interfaces:**
- Consumes: `python-docx` (present), `pypdf` (new pin — resolve via `pip index versions pypdf`, add `pypdf==<exact>` to `requirements.txt`).
- Produces: `extract_text(filename: str, raw: bytes) -> str` (magic-byte validated: `%PDF`, `PK\x03\x04`, else UTF-8 text decode; raises `UnsupportedType`/`EmptyDocument`); `parse_resume_text(text: str, engine: str = "auto") -> dict` with keys `contact{}`/`summary`/`skills[]`/`experience[]`/`education[]`/`projects[]`/`parse_source` (`"auto"` tries LLM then falls back; `"local"` forces regex).

- [ ] **Step 1: Write the failing tests**

```python
SAMPLE_TXT = "Jane Doe\njane@example.com\n+1-555-0100\nSkills: Python, SQL\nExperience:\nSenior Dev at Acme (2020-2024)"

def test_extract_txt_and_docx():
    from src.resume.extraction import extract_text
    assert "Jane Doe" in extract_text("r.txt", SAMPLE_TXT.encode())

def test_parse_local_fallback_extracts_contact_and_skills():
    from src.resume.parser import parse_resume_text
    parsed = parse_resume_text(SAMPLE_TXT, engine="local")
    assert parsed["contact"]["email"] == "jane@example.com"
    assert "Python" in parsed["skills"]
    assert parsed["parse_source"] == "local"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_resumes.py -v -k "extract or parse_local"`
Expected: FAIL with "cannot import name".

- [ ] **Step 3: Write minimal implementation**

`extraction.py`: magic check first 4 bytes; docx via `from docx import Document` reading `doc.paragraphs` text; pdf via `from pypdf import PdfReader` joining `page.extract_text() or ""`; txt via UTF-8 decode; raise `UnsupportedType`/`EmptyDocument` (subclasses of ValueError defined in the module). `parser.py`: `parse_resume_text(text, engine="auto")` — try cloud LLM path (build prompt from existing prompt-loader pattern, call configured LLM client, `json.loads` the reply, validate required keys, `parse_source="llm"`) excepting to local regex (email regex, phone regex, section-header split on lines matching `^(skills|experience|education|projects)\b`, skill bullets split on `[,•\-]`, `parse_source="local"`).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_resumes.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/resume/ tests/test_resumes.py requirements.txt
git commit -m "feat(resume): text extraction and dual-engine parser"
```

### Task 3: Upload pipeline endpoints

**Files:**
- Create: `src/api/routes/resumes.py` (register router in `src/api/main.py` with `require_verified` dependency like other human routers)
- Test: `tests/test_resumes.py` (append)

**Interfaces:**
- Consumes: Task 2 `extract_text`/`parse_resume_text`; `require_verified` from `src/api/deps.py`; `Resume` model.
- Produces: `POST /resumes` (multipart `file`, `label`, `role_tag` → 201 with parsed preview, 413 over 10 MB, 415 bad type, 200 + `{"detail": "already uploaded", "resume_id"}` on SHA-256 hit); `GET /resumes` (list mine); `GET /resumes/{id}` (mine or 404); `DELETE /resumes/{id}` (file + row); `PATCH /resumes/{id}/primary`.

- [ ] **Step 1: Write the failing tests**

```python
import io

@pytest.fixture
def sample_pdf_bytes():
    from pypdf import PdfWriter
    buf = io.BytesIO()
    w = PdfWriter()
    w.add_blank_page(612, 792)
    w.write(buf)
    return buf.getvalue()

@pytest.fixture
def uploaded_resume(client, sample_pdf_bytes):
    r = client.post("/resumes", files={"file": ("r.pdf", sample_pdf_bytes, "application/pdf")},
                    data={"label": "Backend", "role_tag": "backend"})
    assert r.status_code == 201
    return r.json()["id"]

def test_upload_parses_and_lists(client, sample_pdf_bytes):
    r = client.post("/resumes", files={"file": ("r.pdf", sample_pdf_bytes, "application/pdf")},
                    data={"label": "Backend", "role_tag": "backend"})
    assert r.status_code == 201
    assert r.json()["role_tag"] == "backend"

def test_set_primary_flips_old(client, uploaded_resume):
    r = client.patch(f"/resumes/{uploaded_resume}/primary")
    assert r.status_code == 200
    assert r.json()["is_primary"] is True

def test_txt_upload_parses_contact(client):
    body = b"Jane Doe\njane@example.com\nSkills: Python, SQL"
    r = client.post("/resumes", files={"file": ("r.txt", body, "text/plain")},
                    data={"label": "General", "role_tag": "backend"})
    assert r.status_code == 201
    assert r.json()["parsed"]["contact"]["email"] == "jane@example.com"

def test_cross_user_resume_is_404(client):
    assert client.get("/resumes/999999").status_code == 404
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_resumes.py -v -k "upload or cross_user"`
Expected: FAIL with 404 (no route).

- [ ] **Step 3: Write minimal implementation**

Route validates size/type/magic, computes SHA-256, returns early on dup, writes `data/resumes/{user_id}/{uuid}.{ext}`, extracts + parses (LLM failure falls back to local automatically inside `parse_resume_text`), creates row (`parse_source` from result, `parsed_json` = result), returns preview. All reads filter `Resume.user_id == current_user.id`; missing/foreign → 404 (never 403, anti-enumeration).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_resumes.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/api/routes/resumes.py src/api/main.py tests/test_resumes.py
git commit -m "feat(resume): upload pipeline endpoints"
```

### Task 4: Confirm-import merge

**Files:**
- Modify: `src/api/routes/resumes.py` (add `POST /resumes/{id}/confirm`)
- Test: `tests/test_resumes.py` (append)

**Interfaces:**
- Consumes: `Resume.parsed_json`; existing `EvidenceStore` CRUD (`get_or_create_profile`, `add_skill`, `add_experience`, `add_education`, `add_project` — verify exact names in `src/candidate/evidence_store.py` during implementation; they exist per current code).
- Produces: confirm endpoint accepting `{fields: {skills: [...], experience: [...], ...}, mark_primary: bool}`; merges only listed fields with `truth_level="USER_PROVIDED"`; rejected fields never stored.

- [ ] **Step 1: Write the failing tests**

```python
def test_confirm_merges_only_listed_fields(client, uploaded_resume):
    r = client.post(f"/resumes/{uploaded_resume}/confirm", json={
        "fields": {"skills": ["Python"], "experience": []},
        "mark_primary": True,
    })
    assert r.status_code == 200
    assert r.json()["merged"] == {"skills": 1, "experience": 0}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_resumes.py::test_confirm_merges_only_listed_fields -v`
Expected: FAIL with 404 (no route).

- [ ] **Step 3: Write minimal implementation**

Load owned resume, require `parsed_json` present (400 otherwise), write each listed field via EvidenceStore with `USER_PROVIDED`, optionally flip primary (clear old primary first), audit row `resume.confirmed`, commit, return merged counts.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_resumes.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/api/routes/resumes.py tests/test_resumes.py
git commit -m "feat(resume): confirm-import merge"
```

### Task 5: ATS anywhere

**Files:**
- Modify: `src/api/routes/ats.py` (add `POST /ats/check`)
- Test: `tests/test_resumes.py` (append)

**Interfaces:**
- Consumes: `Resume` row + text (file re-read from `storage_path`, never trust client-sent text); existing scanner entry used by `src/api/routes/ats.py` today (read that file first — same call shape); job text from job repo or `jd_text` body (cap 20,000 chars).
- Produces: `{score, gaps[], suggestions[], resume_id, job_id?}`; writes back `ats_last_score`/`ats_checked_at`.

- [ ] **Step 1: Write the failing tests**

```python
def test_ats_check_resume_vs_pasted_jd(client, uploaded_resume):
    r = client.post("/ats/check", json={
        "resume_id": uploaded_resume,
        "jd_text": "Senior Python backend role requiring Python and SQL",
    })
    assert r.status_code == 200
    assert 0 <= r.json()["score"] <= 100
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_resumes.py::test_ats_check_resume_vs_pasted_jd -v`
Expected: FAIL with 404 (no route).

- [ ] **Step 3: Write minimal implementation**

Load owned resume, resolve job text (saved job via repo → its description, or body `jd_text`), run scanner + skill-gap exactly as the existing `/ats/scan` route does, update row score/time, return result. Require exactly one of `job_id`/`jd_text` (400 otherwise).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_resumes.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/api/routes/ats.py tests/test_resumes.py
git commit -m "feat(resume): ATS check for any resume-job pair"
```

### Task 6: Per-application attach + recommender

**Files:**
- Modify: `src/api/routes/applications.py` (accept optional `resume_id` on create + generate endpoints; record `source_resume_id`; new `GET /applications/recommend-resume?job_id=` scoring each library resume and returning the winner).
- Test: `tests/test_resumes.py` (append)

**Interfaces:**
- Consumes: `Resume` rows; existing application create/generate flows.
- Produces: application creation with chosen resume (falls back to primary when omitted); recommender response `{resume_id, score}`.

- [ ] **Step 1: Write the failing tests**

```python
def test_create_application_with_chosen_resume(client, uploaded_resume):
    from src.db import create_session
    from src.models.job import Job
    db = create_session()
    job = Job(title="T", company_name="C", url="http://x.test/1")
    db.add(job)
    db.commit()
    job_id = job.id
    db.close()
    r = client.post("/applications", json={"job_id": job_id, "resume_id": uploaded_resume})
    assert r.status_code in (200, 201)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_resumes.py::test_create_application_with_chosen_resume -v`
Expected: FAIL (unexpected keyword / 422 on `resume_id`).

- [ ] **Step 3: Write minimal implementation**

Accept `resume_id` (verify ownership, 404 otherwise), store on the created document row; recommender loops the user's resumes through the same scorer the ATS task uses and returns the max.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_resumes.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/api/routes/applications.py tests/test_resumes.py
git commit -m "feat(resume): per-application attach and recommender"
```

### Task 7: Frontend + gates + handoff

**Files:**
- Create: `frontend/src/app/(dashboard)/resumes/page.tsx` (library: upload form, list, primary badge, delete), `frontend/src/app/(dashboard)/resumes/[id]/page.tsx` (parsed preview, confirm diff UI, ATS panel with job picker + pasted-JD tab).
- Modify: `frontend/src/lib/api.ts` (resume callers — raw `fetch` with `FormData` for upload since `apiFetch` forces JSON content type; `apiFetch` for the rest), application workspace page (resume picker defaulting to primary).
- Modify: `CHANGELOG.md` (`[Unreleased]` entries).

**Interfaces:**
- Consumes: all backend routes from Tasks 3–6.
- Produces: working UI for upload → confirm → ATS → attach; `tsc`, `lint`, `build` green.

- [ ] **Step 1: Build library + detail pages (follow existing Glass*/Tailwind patterns)**

Upload input accepts `.pdf,.docx,.txt`; confirm screen renders parsed fields with per-field checkboxes posting only confirmed fields. Application workspace shows a tailoring diff view: the library base resume text side-by-side with the latest generated variant for that application (both fetched via existing document endpoints; pure display, no new API).

- [ ] **Step 2: Wire picker into the application workspace**

Picker lists library resumes, preselects primary; choice sent as `resume_id` on create/generate calls.

- [ ] **Step 3: Verify frontend gates**

Run: `npx tsc --noEmit`, `npm run lint`, `npm run build` (in `frontend/`)
Expected: all green, new routes present in build output.

- [ ] **Step 4: Run full gates + commit**

Run: `ruff check src/`, `ruff format --check src/`, `mypy src/ --ignore-missing-imports --no-error-summary`, `bandit -r src/ -c pyproject.toml --severity-level medium`, full `pytest tests/`, fresh-PostgreSQL `alembic upgrade head` + `alembic check` (new migration must apply clean; only pre-documented noise may remain).
Expected: all green.

```bash
git add frontend/src/app/ frontend/src/lib/api.ts CHANGELOG.md
git commit -m "feat(resume): frontend library flows"
```
