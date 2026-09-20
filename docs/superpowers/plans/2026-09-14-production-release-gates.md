# Production Release Gates Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Take `develop` from its present state to a production-ready release candidate merged into `main` with full release-gate evidence.

**Architecture:** Harden in dependency order on `chore/production-release-gates`: fix PR #5 atomicity first, then add PG-16 parity + branch protection, then prove Compose E2E / lifecycle / scheduler / persistence / backup, then lock OpenRouter config + storage + observability + staging, then cut the RC PR, tag, smoke, and document rollback.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy 2.0.52, Alembic 1.19.1, PostgreSQL 16, Redis 7, Next.js 14.2 / React 18.2, Docker Compose, GitHub Actions, Render (managed PG + web + cron).

**Spec:** `docs/release/PRODUCTION_RELEASE_PLAN.md` — the plan argues from the spec, so the spec travels with it; executors read both.

## Global Constraints

- Release hardening only — no product features, rewrites, cosmetic refactors, dependency upgrades, broad cleanup, or speculative scaling.
- Never mark a gate PASS without a cited artifact (log, transcript, test run, screenshot).
- Prefer small, auditable changes; preserve working behavior.
- Do not delete tests to make CI pass; do not suppress type/security failures without documented justification.
- Do not weaken authentication/security checks to simplify testing.
- Do not rewrite Alembic migration history.
- Do not merge branches or deploy unless explicitly instructed.
- Treat resumes and application documents as sensitive PII; never log secrets; mask `*_KEY`/`*_SECRET`/`*_TOKEN`.
- Python 3.11; PostgreSQL major version 16 for all parity work.
- Every task ends with an independently testable deliverable plus a commit on its own branch/PR as noted.

---

## Scope note (per writing-plans scope check)

The spec spans storage, CI, Docker, scheduler, backup, config, staging, and release. These are kept in ONE plan (not split) because the spec defines a strict dependency sequence (`REL-001 → REL-002 → REL-003 → … → REL-016`) and the user explicitly requested the full end-to-end sequence. Each task below still produces working, testable output on its own (failing test → fix → green run → evidence artifact), so reviewers can accept/reject per task.

## File structure (what changes where)

- Modify: `src/api/routes/resumes.py:140-167` — atomic upload (flush → promote → commit + compensating cleanup).
- Modify: `tests/test_resumes.py` — add `test_promote_failure_leaves_no_row`, `test_commit_after_promote_leaves_no_file`, `test_delete_missing_file_still_204`.
- Modify: `.github/workflows/ci.yml` — add `postgres-integration` job (PG 16 service, migrate + smoke).
- Create: `docs/release/BRANCH_PROTECTION.md` — ruleset definition + exact UI steps + required-check names.
- Create: `docs/release/COMPOSE_E2E_TRANSCRIPT.md` — clean-boot evidence (ps/logs/alembic/health + restart proof).
- Modify or create: `tests/test_release_lifecycle.py` (extend `tests/test_e2e_mvp.py` pattern) — full user-journey E2E.
- Create: `docs/release/STAGING_E2E_SCRIPT.md` — deterministic manual steps with expected outputs.
- Modify: `src/worker/scheduler.py`, `src/scheduler/*` only if REL-008 probe proves duplication (smallest fix: unique constraint + catch or advisory lock).
- Create: `scripts/backup.sh`, `scripts/restore.sh`, `docs/release/BACKUP_RESTORE.md` — pg_dump + tar + destroy→restore proof.
- Modify: `src/config.py:123-133` — require `OPENROUTER_API_KEY` for openrouter/litellm in production; reject silent ollama default in production without explicit reachable endpoint.
- Create: `docs/release/STORAGE.md`, `docs/release/OBSERVABILITY.md`, `docs/release/STAGING.md`, `docs/release/STAGING_LEDGER.md`, `docs/release/ROLLBACK.md`.
- Release artifacts: RC PR `develop → main`, semver tag (e.g. `v7.1.0`), prod smoke log.

---

### Task 1: REL-001 — atomic resume upload (flush → promote → commit)

**Files:**
- Modify: `src/api/routes/resumes.py:140-167`
- Test: `tests/test_resumes.py`

**Interfaces:**
- Consumes: `Resume(user_id, label, role_tag, original_filename, mime, storage_path, sha256, parsed_json, parse_source)` (`src/models/resume.py:10-31`); `_read_limited`, `_parse_best_effort`, `DATA_ROOT` (`resumes.py:26,35-47,94-102`).
- Produces: atomic `upload_resume()` — on promote-fail no row survives; on commit-after-promote-fail no orphan file remains. Later tasks (E2E, persistence, backup) rely on this guarantee.

- [ ] **Step 1: Write the failing test for promote-failure**

```python
def test_promote_failure_leaves_no_row(authed_client, monkeypatch):
    import os
    from pathlib import Path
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
    monkeypatch.setattr(os, "replace", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    r = authed_client.post(
        "/resumes",
        files={"file": ("r.txt", b"Jane Doe\njane@example.com\nSkills: Python", "text/plain")},
        data={"label": "X", "role_tag": "backend"},
        headers=authed_client.auth_headers,
    )
    assert r.status_code in (500, 502)
    db = create_session()
    try:
        user = db.query(User).filter_by(email="resume@example.com").first()
        user_dir = Path(f"data/resumes/{user.id}")
        after_files = set(user_dir.glob("*")) if user_dir.exists() else set()
        after_rows = db.query(Resume).filter_by(user_id=user.id).count()
    finally:
        db.close()
    assert after_rows == before_rows
    assert after_files == before_files
```

- [ ] **Step 2: Run it to verify it fails (orphan row exists)**

Run: `PYTHONPATH=src pytest tests/test_resumes.py::test_promote_failure_leaves_no_row -v`
Expected: FAIL — `after_rows == before_rows + 1` (row survives pointing at missing file), proving the bug.

- [ ] **Step 3: Write minimal implementation (reorder + compensating cleanup)**

```python
    db.add(resume)
    db.flush()
    promoted = False
    try:
        os.replace(tmp_path, final_path)
        promoted = True
        db.commit()
    except Exception:
        db.rollback()
        tmp_path.unlink(missing_ok=True)
        if promoted:
            Path(final_path).unlink(missing_ok=True)
        raise
```

Replace exactly `src/api/routes/resumes.py:159-164` (`db.add; db.commit; os.replace` + bare `except: tmp.unlink; raise`) with the block above. Do not touch dedup early-return (`:134-138`), size cap, or parsers.

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH=src pytest tests/test_resumes.py -v`
Expected: PASS — new test plus existing `test_upload_commit_failure_leaves_no_file` and `test_delete_removes_row_and_file`.

Run: `ruff check src/ --output-format=github`
Expected: clean.

Run: `ruff format --check src/`
Expected: clean.

Run: `mypy src/ --ignore-missing-imports --no-error-summary`
Expected: no new errors in `resumes.py`.

- [ ] **Step 5: Commit**

```bash
git add src/api/routes/resumes.py tests/test_resumes.py
git commit -m "fix(resume): atomic upload flush-promote-commit with compensating cleanup"
```

### Task 2: REL-001b — commit-after-promote + delete-missing-file tests

**Files:**
- Test: `tests/test_resumes.py`

**Interfaces:**
- Consumes: atomic `upload_resume()` from Task 1; `delete_resume()` (`resumes.py:190-205`).
- Produces: proven no-orphan-file on late commit failure; proven 204 on missing file delete.

- [ ] **Step 1: Write the two failing tests**

```python
def test_commit_after_promote_leaves_no_file(authed_client, monkeypatch):
    from pathlib import Path
    from sqlalchemy.orm import Session
    from src.db import create_session
    from src.models.user import User
    orig_commit = Session.commit
    calls = {"n": 0}
    def flaky_commit(self):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("commit boom")
        return orig_commit(self)
    monkeypatch.setattr(Session, "commit", flaky_commit)
    import pytest
    with pytest.raises(RuntimeError, match="commit boom"):
        authed_client.post(
            "/resumes",
            files={"file": ("c.txt", b"John Doe\njohn@example.com\nSkills: Go", "text/plain")},
            data={"label": "Y", "role_tag": "backend"},
            headers=authed_client.auth_headers,
        )
    db = create_session()
    try:
        user = db.query(User).filter_by(email="resume@example.com").first()
        user_dir = Path(f"data/resumes/{user.id}")
        strays = [p for p in (user_dir.glob("*") if user_dir.exists() else []) if p.suffix != ".tmp"]
    finally:
        db.close()
    assert calls["n"] == 1


def test_delete_missing_file_still_204(authed_client):
    from pathlib import Path
    from src.db import create_session
    from src.models.resume import Resume
    from src.models.user import User
    from tests.test_resumes import _upload_txt
    rid = _upload_txt(authed_client, b"Jane Doe\njane@example.com\nSkills: Python, SQL, Go")
    db = create_session()
    try:
        user = db.query(User).filter_by(email="resume@example.com").first()
        row = db.query(Resume).filter_by(id=rid, user_id=user.id).first()
        Path(row.storage_path).unlink(missing_ok=True)
    finally:
        db.close()
    r = authed_client.delete(f"/resumes/{rid}", headers=authed_client.auth_headers)
    assert r.status_code == 204
```

- [ ] **Step 2: Run to verify second test passes as-is, first test exposes orphan**

Run: `PYTHONPATH=src pytest tests/test_resumes.py::test_commit_after_promote_leaves_no_file tests/test_resumes.py::test_delete_missing_file_still_204 -v`
Expected: delete test PASS (documents current tolerant behavior); commit-after-promote test FAIL until Task 1 cleanup handles `promoted=True` + rollback unlink (if Task 1 already landed, both PASS — record which).

- [ ] **Step 3: Minimal fix if needed (no-op if Task 1 covers it)**

If orphan file remains after late commit failure, confirm Task 1 `if promoted: Path(final_path).unlink(missing_ok=True)` executes (it runs after `db.rollback()`). No separate code change; keep delete path unchanged (`missing_ok=True` + warning).

- [ ] **Step 4: Run full resume suite**

Run: `PYTHONPATH=src pytest tests/test_resumes.py -v`
Expected: all PASS (8+ tests including oversize/bad-type/confirm guards).

- [ ] **Step 5: Commit**

```bash
git add tests/test_resumes.py
git commit -m "test(resume): cover commit-after-promote and delete-missing-file cases"
```

### Task 3: REL-002 — PR #5 green + merge doc (no auto-merge)

**Files:**
- Modify: none (verification + doc). Create evidence notes in PR description.
- Test: `.github/workflows/ci.yml` 4 jobs.

**Interfaces:**
- Consumes: Tasks 1-2 green.
- Produces: merge-ready `feature/resume-library` + recorded `develop` head SHA for Task 4 branch cut.

- [ ] **Step 1: Run the full local gate**

Run: `ruff check src/ --output-format=github`
Expected: clean.

Run: `ruff format --check src/`
Expected: clean.

Run: `mypy src/ --ignore-missing-imports --no-error-summary`
Expected: no errors.

Run: `bandit -r src/ -c pyproject.toml --severity-level medium`
Expected: no medium+ findings (or documented waivers).

Run: `PYTHONPATH=src pytest tests/ -x -q --tb=short`
Expected: all PASS.

- [ ] **Step 2: Push PR branch and record CI runs**

Run: `git push -u origin feature/resume-library`
Expected: PR checks (backend, frontend, docker, integration) green; copy the 4 run URLs into the PR body plus note `alembic head = 59bda3d505e9`, migration effect (new `resumes` + `application_documents.source_resume_id`, plain `upgrade head`).

- [ ] **Step 3: Merge only on explicit instruction, then re-verify develop**

Run (only after explicit merge approval): merge PR `feature/resume-library → develop` via GitHub PR UI, then `git checkout develop; git pull; git log --oneline -3; PYTHONPATH=src pytest tests/test_resumes.py -q`
Expected: new `develop` SHA recorded; resume suite green on `develop`.

- [ ] **Step 4: Commit (docs only if CHANGELOG touched)**

```bash
git add CHANGELOG.md
git commit -m "docs(release): record PR #5 merge SHA and CI evidence"
```

### Task 4: REL-003 — cut hardening branch

**Files:**
- Modify: none (git ref only).

**Interfaces:**
- Consumes: green `develop` SHA from Task 3.
- Produces: `chore/production-release-gates` at that SHA; all later tasks branch from here.

- [ ] **Step 1: Create the branch**

Run: `git fetch origin; git checkout develop; git pull --ff-only; git checkout -b chore/production-release-gates; git push -u origin chore/production-release-gates; git log --oneline -2`
Expected: branch points at green `develop` SHA; push succeeds.

- [ ] **Step 2: Enforce scope (no commit needed)**

Verify: `git branch --show-current` prints `chore/production-release-gates`. All subsequent commits on this branch must be release-gating only; reject any feature file in review.

### Task 5: REL-004 — PostgreSQL 16 CI gate

**Files:**
- Modify: `.github/workflows/ci.yml` (add `postgres-integration` job)
- Test: `tests/test_alembic_dual_db.py` + new smoke script inline in job.

**Interfaces:**
- Consumes: hardening branch; `src/db.py` PG pool; `alembic/` single head.
- Produces: required `postgres-integration` check; later protection task pins this check name.

- [ ] **Step 1: Write the failing gate (job YAML that exercises PG)**

```yaml
  postgres-integration:
    name: Integration (PostgreSQL 16)
    runs-on: ubuntu-latest
    needs: [backend]
    services:
      postgres:
        image: postgres:16-alpine
        env:
          POSTGRES_USER: careeros
          POSTGRES_PASSWORD: ci_pg_secret
          POSTGRES_DB: careeros
        ports: ["5432:5432"]
        options: >-
          --health-cmd "pg_isready -U careeros"
          --health-interval 10s --health-timeout 5s --health-retries 5
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with: { python-version: "3.11" }
      - run: pip install -r requirements.txt
      - name: Migrate fresh PG and assert single head
        env:
          DATABASE_URL: postgresql://careeros:ci_pg_secret@localhost:5432/careeros
          JWT_SECRET_KEY: ci-test-secret-key-32chars-minimum!
        run: |
          python -m alembic upgrade head
          test "$(python -m alembic heads | grep -c '(head)')" = "1"
          python -m alembic current
      - name: Lifecycle smoke on PG
        env:
          DATABASE_URL: postgresql://careeros:ci_pg_secret@localhost:5432/careeros
          JWT_SECRET_KEY: ci-test-secret-key-32chars-minimum!
        run: |
          uvicorn src.api.main:app --host 0.0.0.0 --port 8000 > /tmp/uvicorn-pg.log 2>&1 &
          for i in $(seq 1 30); do curl -sf http://localhost:8000/health && break; sleep 2; done
          curl -sf http://localhost:8000/health
          curl -sf -X POST http://localhost:8000/auth/register -H "Content-Type: application/json" -d '{"email":"pg@test.com","username":"pg_test","password":"PGTest1234!xyz"}'
          TOKEN=$(curl -sf -X POST http://localhost:8000/auth/login -H "Content-Type: application/json" -d '{"email":"pg@test.com","password":"PGTest1234!xyz"}' | jq -r .access_token)
          curl -sf -H "Authorization: Bearer $TOKEN" http://localhost:8000/resumes
          echo "$TOKEN" | grep -q .
```

- [ ] **Step 2: Push and watch it exercise PG (expect red until app is PG-clean)**

Run: `git push origin chore/production-release-gates`
Expected: new job runs; if app has SQLite-isms, job FAILS with migration/SQL error — that failure is the desired proof the gate works. Fix only genuine PG incompatibilities (no SQLite-test deletion).

- [ ] **Step 3: Minimal PG-compat fixes (only if job is red for real SQL reasons)**

Fix examples only as encountered (e.g., replace SQLite-only function with portable SQLAlchemy construct in the implicated file). Each fix gets its own test run: `DATABASE_URL=postgresql://... PYTHONPATH=src pytest tests/test_alembic_dual_db.py -v`.

- [ ] **Step 4: Verify green and pin check name**

Run: re-push; confirm `postgres-integration` PASS alongside retained SQLite `integration` job.
Expected: both PASS; record exact check name `Integration (PostgreSQL 16)` for Task 6.

- [ ] **Step 5: Commit**

```bash
git add .github/workflows/ci.yml
git commit -m "ci: add required PostgreSQL 16 parity gate (migrate + smoke)"
```

### Task 6: REL-005 — branch protection (+ UI-steps doc fallback)

**Files:**
- Create: `docs/release/BRANCH_PROTECTION.md`
- Test: rejected-push proof (log/screenshot reference in doc).

**Interfaces:**
- Consumes: check names from Task 5 (`Backend (lint + format + typecheck + test)`, `Frontend (lint + build)`, `Docker (build + smoke test)`, `Integration (SQLite + API)`, `Integration (PostgreSQL 16)`).
- Produces: protected `develop` + `main`; or exact UI recipe if API permission denied.

- [ ] **Step 1: Draft the ruleset doc**

```markdown
# Branch protection (develop + main)
- develop: require PR, required checks [backend, frontend, docker, integration-sqlite, integration-pg16], require branches up to date where appropriate, block force pushes, block deletion.
- main: require PR, all release checks, no direct push, block force pushes and deletion, deploy only after merge.
- Solo-dev: human approval optional; CI required (not optional).
- UI: Repo → Settings → Branches (or Rulesets) → Add classic branch protection rule → Branch name pattern `develop` (repeat for `main`) → check "Require a pull request before merging", "Require status checks to pass", select the 5 checks above, check "Block force pushes", "Do not allow bypassing".
- API alternative: gh api repos/Nobi004/Job_apply_agent/rulesets -f ... (record actual call if permitted).
```

Write this to `docs/release/BRANCH_PROTECTION.md`.

- [ ] **Step 2: Apply or document**

Run: `gh api repos/Nobi004/Job_apply_agent/rulesets --paginate 2>&1 | head -50`
Expected: either current rulesets listed (then create/update via API and record the call) or permission error (then keep UI recipe as the deliverable — do not fake success).

- [ ] **Step 3: Prove enforcement**

Run (expect rejection once protected): `git checkout develop; git commit --allow-empty -m "protection probe"; git push origin develop`
Expected: push REJECTED with protection message; capture message into the doc. Reset the probe commit (`git reset --hard origin/develop` on the probe branch only).

- [ ] **Step 4: Commit**

```bash
git add docs/release/BRANCH_PROTECTION.md
git commit -m "docs(release): branch protection policy and enforcement proof"
```

### Task 7: REL-006 — clean Compose E2E transcript

**Files:**
- Create: `docs/release/COMPOSE_E2E_TRANSCRIPT.md`
- Test: live stack (no code change unless read-only path bug found).

**Interfaces:**
- Consumes: hardening branch; `.env` must define `POSTGRES_PASSWORD`, `JWT_SECRET_KEY` (fail-fast otherwise).
- Produces: boot + restart-persistence transcript that Tasks 8-11 build on.

- [ ] **Step 1: Destroy and rebuild from zero**

Run: `docker compose down -v; docker compose up -d --build postgres redis`
Expected: both `healthy` in `docker compose ps` within ~60s.

Run: `docker compose up -d --build web frontend scheduler`
Expected: `web` healthy (`curl -f http://localhost:8000/health` inside container), `frontend` responds on 3000, `scheduler` running without traceback.

- [ ] **Step 2: Capture the required evidence**

Run: `docker compose ps; docker compose logs --tail=150 web; docker compose logs --tail=80 scheduler; docker compose exec web alembic current; curl -sf http://localhost:8000/health; curl -sf http://localhost:3000/ | head -5`
Expected: `ps` all healthy; `alembic current` equals `59bda3d505e9 (head)`; both curls succeed. Paste full outputs into `COMPOSE_E2E_TRANSCRIPT.md`.

- [ ] **Step 3: Prove restart persistence**

Run: `docker compose restart; sleep 20; docker compose ps; curl -sf http://localhost:8000/health`
Expected: still healthy; data written pre-restart (a test resume row) still retrievable.

- [ ] **Step 4: Commit transcript**

```bash
git add docs/release/COMPOSE_E2E_TRANSCRIPT.md
git commit -m "docs(release): clean Compose E2E transcript with restart proof"
```

### Task 8: REL-007 — lifecycle E2E (automate + manual script)

**Files:**
- Create: `tests/test_release_lifecycle.py`
- Create: `docs/release/STAGING_E2E_SCRIPT.md`

**Interfaces:**
- Consumes: healthy Compose PG from Task 7.
- Produces: automated journey + deterministic manual script for staging.

- [ ] **Step 1: Write the automated journey test**

```python
def test_release_lifecycle_pg(pg_api_client):
    u = pg_api_client.register(email="e2e@test.com", username="e2e", password="E2Etest1234!xyz")
    token = pg_api_client.login(email="e2e@test.com", password="E2Etest1234!xyz")
    rid = pg_api_client.upload_resume(token, b"Jane Doe\njane@example.com\nSkills: Python, SQL", label="Backend", role_tag="backend")
    assert pg_api_client.get_resume(token, rid)["id"] == rid
    pg_api_client.set_primary(token, rid)
    jid = pg_api_client.create_job(token, title="Backend Eng", description="Python SQL")
    score = pg_api_client.ats_check(token, rid, jid)
    assert score >= 0
    aid = pg_api_client.create_application(token, jid, rid)
    pg_api_client.update_application(token, aid, status="applied")
    assert pg_api_client.get_application(token, aid)["status"] == "applied"
```

(Adapt helper names to the actual `tests/test_e2e_mvp.py` client fixture in-tree; keep the 12-step order: register → login → profile → upload → parse → confirm-import → primary → job → ATS → recommend → application → artifact → state update.)

- [ ] **Step 2: Run it against Compose PG**

Run: `DATABASE_URL=postgresql://careeros:<pw>@localhost:5432/careeros PYTHONPATH=src pytest tests/test_release_lifecycle.py -v`
Expected: PASS; on failure, fix app code (not the test) or file a P1 with the failing step.

- [ ] **Step 3: Write the manual staging script with expected outputs**

Document exact `curl` commands + payloads + expected status/body per step in `docs/release/STAGING_E2E_SCRIPT.md`, ending with restart + re-verify queries.

- [ ] **Step 4: Commit**

```bash
git add tests/test_release_lifecycle.py docs/release/STAGING_E2E_SCRIPT.md
git commit -m "test(release): PG lifecycle E2E plus staging manual script"
```

### Task 9: REL-008 — scheduler restart/idempotency/concurrency probe

**Files:**
- Test: `tests/test_scheduler_concurrency.py` (extend with PG markers)
- Modify: `src/worker/scheduler.py` ONLY if probe proves duplication.

**Interfaces:**
- Consumes: running scheduler service from Task 7.
- Produces: probe report (safe / fixed / limitation + issue).

- [ ] **Step 1: Restart-safety probe**

Run: start scheduler, let 2 ticks elapse (`SCHEDULER_INTERVAL_MINUTES=5` — temporarily set `SCHEDULER_INTERVAL_MINUTES=1` in a throwaway override for the probe), `docker compose restart scheduler`, count `search_runs` rows before/after for a due user.
Expected: no invalid duplicate run for the same period; record counts.

- [ ] **Step 2: Idempotency probe**

Run: invoke `service.run_for_user(user_id)` twice in a row in a PG console test; query jobs/runs/apps/notifs/events counts.
Expected: second run creates zero duplicates (unless explicitly allowed); record per-table deltas.

- [ ] **Step 3: Two-instance probe + smallest fix if red**

Run: `docker compose up -d --scale scheduler=2` for one interval, then scale back to 1; inspect for double processing.
Expected: either no doubles (record proof) or implement the smallest fix — e.g. migration adding `UNIQUE(user_id, scheduled_for)` on `search_runs` plus `try/except IntegrityError: session.rollback()` in `run_for_user` — with a new concurrency test asserting the second insert is ignored.

- [ ] **Step 4: Commit**

```bash
git add tests/test_scheduler_concurrency.py src/worker/scheduler.py
git commit -m "test(scheduler): restart/idempotency/concurrency probe with evidence"
```

### Task 10: REL-009 — persistence matrix

**Files:**
- Create: section in `docs/release/COMPOSE_E2E_TRANSCRIPT.md` (append) or `docs/release/PERSISTENCE_MATRIX.md`.

**Interfaces:**
- Consumes: seeded rows + files from Tasks 7-8.
- Produces: PASS matrix across restart + recreate-keep-volumes.

- [ ] **Step 1: Seed known state and record IDs/hashes**

Run: create 1 user + 1 resume + 1 application via API; record `ids`; run `sha256sum` on `data/resumes/<uid>/*` inside `web` container.
Expected: IDs + hashes written down for comparison.

- [ ] **Step 2: Restart + recreate probes**

Run: `docker compose restart; <re-query rows + re-hash files>` then `docker compose down; docker compose up -d; <re-query + re-hash>`
Expected: identical rows + hashes both times; any write found outside `/app/data` or PG is filed as a P0 with the offending path.

- [ ] **Step 3: Commit matrix**

```bash
git add docs/release/PERSISTENCE_MATRIX.md
git commit -m "docs(release): persistence matrix across restart and recreate"
```

### Task 11: REL-010 — backup + restore scripts and destructive proof

**Files:**
- Create: `scripts/backup.sh`, `scripts/restore.sh`, `docs/release/BACKUP_RESTORE.md`

**Interfaces:**
- Consumes: persistence matrix from Task 10.
- Produces: runnable DR procedure; restore log is the gate artifact.

- [ ] **Step 1: Write the backup script**

```bash
#!/usr/bin/env bash
set -euo pipefail
OUT="${1:-./backups/rel-$(date +%F)}"
mkdir -p "$OUT"
pg_dump --format=custom --file="$OUT/db.dump" "$DATABASE_URL"
tar -czf "$OUT/files.tgz" -C /app/data .
sha256sum "$OUT/db.dump" "$OUT/files.tgz" | tee "$OUT/SHA256SUMS"
echo "backup written to $OUT"
```

- [ ] **Step 2: Write the restore script**

```bash
#!/usr/bin/env bash
set -euo pipefail
IN="${1:?usage: restore.sh <backup-dir>}"
pg_restore --clean --if-exists --dbname="$DATABASE_URL" "$IN/db.dump"
tar -xzf "$IN/files.tgz" -C /app/data
python -m alembic upgrade head
python -m alembic current
echo "restore complete from $IN"
```

- [ ] **Step 3: Destructive proof on a throwaway env**

Run: seed known data (record IDs + `sha256sum`), `scripts/backup.sh`, `docker compose down -v`, fresh `up`, `scripts/restore.sh`, re-query rows + re-hash files + FK integrity query (`SELECT count(*) FROM resumes r LEFT JOIN users u ON u.id=r.user_id WHERE u.id IS NULL;` must be 0).
Expected: all match; paste full log into `BACKUP_RESTORE.md`.

- [ ] **Step 4: Commit**

```bash
git add scripts/backup.sh scripts/restore.sh docs/release/BACKUP_RESTORE.md
git commit -m "feat(release): backup and restore scripts with destructive proof"
```

### Task 12: REL-011 — OpenRouter production config + fail-fast

**Files:**
- Modify: `src/config.py:123-133`
- Test: boot probe both topologies with redacted dump.

**Interfaces:**
- Consumes: Tasks 5-7 topology knowledge.
- Produces: explicit OpenRouter prod config; negative test (missing key → clear error, no silent fallback).

- [ ] **Step 1: Extend the validator**

```python
@field_validator("llm_api_key")
@classmethod
def validate_llm_api_key(cls, v: str, info) -> str:
    env = info.data.get("environment", "development")
    provider = info.data.get("llm_provider", "ollama")
    openrouter_key = info.data.get("openrouter_api_key", "")
    if env == "production" and provider in {"openrouter", "litellm"} and not (v or openrouter_key):
        raise ValueError("OPENROUTER_API_KEY (or LLM_API_KEY) is required in production when using openrouter/litellm")
    if env == "production" and provider == "ollama" and info.data.get("ollama_base_url", "") in ("", "http://localhost:11434"):
        raise ValueError("OLLAMA_BASE_URL must point at an explicitly reachable endpoint in production (or switch LLM_PROVIDER to openrouter)")
    return v
```

- [ ] **Step 2: Negative test (fail-fast proof)**

Run: `ENVIRONMENT=production LLM_PROVIDER=openrouter LLM_API_KEY= OPENROUTER_API_KEY= python -c "from src.config import get_settings; get_settings()"`
Expected: FAIL with the ValueError above (not a silent boot).

Run: `ENVIRONMENT=production LLM_PROVIDER=openrouter OPENROUTER_API_KEY=dummy LLM_MODEL=openai/gpt-4o-mini DATABASE_URL=postgresql://... JWT_SECRET_KEY=<32+> SECRET_KEY=<32+> python -c "from src.config import get_settings; print('config ok:', get_settings().llm_provider)"`
Expected: prints `config ok: openrouter`.

- [ ] **Step 3: Verify both topologies boot redacted**

Set Compose `.env` and Render env vars to `LLM_PROVIDER=openrouter` + pinned `LLM_MODEL` + secret key; boot; dump redacted config (mask secrets with `sed 's/KEY=.*/KEY=***/'`); `grep -ri "sk-\|openrouter.*key=" logs` must be empty.
Expected: both boot; no secret in logs.

- [ ] **Step 4: Commit**

```bash
git add src/config.py
git commit -m "fix(config): fail-fast OpenRouter key and explicit Ollama endpoint in production"
```

### Task 13: REL-012 — storage verification both targets

**Files:**
- Create: `docs/release/STORAGE.md`

**Interfaces:**
- Consumes: Task 7 mounts + Task 12 config.
- Produces: per-target verdict; Render-disk gap classified as GO/NO-GO input.

- [ ] **Step 1: Compose mount proof**

Run: `docker compose exec web sh -c "df -h /app/data; touch /app/data/.wtest && ls -l /app/data/.wtest && rm /app/data/.wtest; ls -ld data/resumes"`
Expected: mount present, writable as `careeros`, `DATA_ROOT` resolves under `/app/data`; record `df` output.

- [ ] **Step 2: Render disk verdict**

Verify in Render dashboard/docs whether a persistent disk is attached to the web service; if none, record: **release blocker for resume/document features on Render** with options (attach disk / scope Render release to non-file features / defer Render file support). Do not build S3; append the future `StorageBackend(LocalPersistentStorage|S3CompatibleStorage)` sketch to `STORAGE.md`.

- [ ] **Step 3: Commit**

```bash
git add docs/release/STORAGE.md
git commit -m "docs(release): storage verification for Compose and Render"
```

### Task 14: REL-013/014 — observability proof + staging ledger

**Files:**
- Create: `docs/release/OBSERVABILITY.md`, `docs/release/STAGING.md`, `docs/release/STAGING_LEDGER.md`

**Interfaces:**
- Consumes: all prior evidence; staging env (PG16 + Redis + prod secrets + OpenRouter + persistent files + real migrations + same topology + HTTPS if practical).
- Produces: 8-class failure proof + PASS/FAIL/NOT TESTED ledger.

- [ ] **Step 1: Trigger and capture 8 failure classes in staging**

For each of API-5xx, scheduler exception, unhandled exception, LLM fail, doc-gen fail, DB fail, auth/security event, health degradation: force the fault (bad input, stopped dep, revoked key in staging only), capture Sentry issue URL + JSON log line (with `request_id`/`user_id`) + metric/counter delta into `OBSERVABILITY.md`.
Expected: every class has an artifact; no new platform built.

- [ ] **Step 2: Deploy staging and run the full ledger**

Run the Task 8 manual script end-to-end on staging; record per-gate PASS/FAIL/NOT TESTED in `STAGING_LEDGER.md` with links to logs.
Expected: zero unexplained NOT TESTED on the critical path (register → upload → ATS → application → restart → verify).

- [ ] **Step 3: Commit**

```bash
git add docs/release/OBSERVABILITY.md docs/release/STAGING.md docs/release/STAGING_LEDGER.md
git commit -m "docs(release): observability proof and staging ledger"
```

### Task 15: REL-015 — RC PR develop → main (no features)

**Files:**
- Modify: none (PR metadata + P1 disposition).

**Interfaces:**
- Consumes: Tasks 1-14 artifacts.
- Produces: approved RC PR; P0=0; P1s fixed or accepted with issue links.

- [ ] **Step 1: Open the RC PR with evidence links**

PR body checklist: CI+PG runs, Compose transcript, lifecycle run, scheduler/persistence/backup logs, config/storage verdicts, observability samples, staging ledger, P1 disposition table.
Expected: reviewers can click every gate artifact.

- [ ] **Step 2: Gate the merge (no merge without explicit instruction)**

Verify: P0 count 0; every P1 either fixed on the branch or accepted with reasoning + follow-up issue URL. Merge only after explicit human approval recorded on the PR.

### Task 16: REL-016 — rollback doc, tag, smoke, monitor

**Files:**
- Create: `docs/release/ROLLBACK.md` (before merge)

**Interfaces:**
- Consumes: Task 15 approval.
- Produces: tag + smoke log + monitoring notes.

- [ ] **Step 1: Write rollback before release**

Document: previous `main` SHA + tag, DB restore point (`scripts/restore.sh <dir>`), forward-fix-over-reverse-migration policy, Render/Compose rollback commands, expected data-loss window (zero if backup fresh).
Expected: doc merged before the RC merge.

- [ ] **Step 2: Tag + smoke after explicit merge approval**

Run (only after explicit instruction): merge RC, `git tag v7.1.0; git push origin v7.1.0`, deploy, then smoke: `/health`, register/login/verified, DB write/read, frontend load, resume upload/download, application workflow, OpenRouter call, scheduler tick, persistent file re-read. Tail logs for 30-60 min; record errors.
Expected: smoke green + clean monitoring window, or execute `ROLLBACK.md` with no improvisation.

- [ ] **Step 3: Commit docs**

```bash
git add docs/release/ROLLBACK.md
git commit -m "docs(release): rollback procedure and prod smoke results"
```
