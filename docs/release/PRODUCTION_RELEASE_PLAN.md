# Production Release Plan — Job_apply_agent (`develop` → RC → `main`)

> Scope: release hardening only. No product features, rewrites, cosmetic refactors, or speculative scaling.
> Target topologies (both must work): **(a)** Docker Compose VPS (`docker-compose.yml`: postgres:16-alpine, redis:7-alpine, web, frontend, bot, scheduler) and **(b)** Render managed (`render.yaml`: web + `job-search-db` starter PG).
> Production LLM: **OpenRouter** (explicit, fail-fast). Storage for this release: **local persistent volume + proven backup/restore** (no S3 build now; document `StorageBackend` as post-release).
> Branch: hardening branch `chore/production-release-gates` cut from green `develop`. Solo-dev: human approval optional, CI enforcement not optional.
> Rules: inspect before editing; never mark PASS without evidence; prefer small auditable changes; never delete/suppress tests, types, or security gates to go green; never weaken auth; never rewrite migration history; never merge/deploy without explicit instruction; treat resumes/docs as sensitive PII.

---

## 1. Executive Summary

**Current release readiness: NOT READY — `develop` must not become RC yet.**

Major risks (evidence-backed, not theoretical):

1. **P0 — PR #5 storage atomicity bug verified present.** `src/api/routes/resumes.py:159-161` runs `db.add → db.commit → os.replace(tmp, final)`; `except:163` only unlinks tmp. If `os.replace` fails (disk-full, perms, AV lock, cross-device), the committed `Resume.storage_path` points to a missing file. No test covers this branch. This corrupts user data and poisons every downstream gate (E2E, persistence, backup, staging).
2. **P0 — No PostgreSQL parity.** CI `integration` job (` .github/workflows/ci.yml:116-159`) is SQLite + `/health` + 401 + register/login only. PG FK/unique/transaction semantics are never gated, while production is PG (`docker-compose.yml:75`, `render.yaml:12-15`). `alembic.ini` still defaults to SQLite.
3. **P0 — No backup/restore.** Grep `backup|pg_dump|restore` hits only log-rotation and Sentry. No `scripts/backup*`, no documented procedure, no restore proof.
4. **P0 — Production LLM misconfiguration risk.** `src/config.py:54` defaults `LLM_PROVIDER=ollama`; Compose (`docker-compose.yml:77-78,183-184,229-230`) and Render (no LLM vars at all) ship that default with no Ollama service. `src/api/routes/resumes.py:67-91` `_llm_client()` silently returns `None` → local-parser fallback. Cloud-key validator (`src/config.py:123-133`) only checks `LLM_API_KEY`, not `OPENROUTER_API_KEY` for `provider=openrouter`.
5. **P0 — Storage topology drift.** Compose persists via `postgres-data:/var/lib/postgresql/data` + `app-data:/app/data` (`docker-compose.yml:9,92,276-277`) with `read_only:true` services. Render defines no disk, no Redis, no frontend/scheduler/bot services (`render.yaml:1-58`). If Render is used for file features without a disk, resumes/docs are lost on redeploy. `DATA_ROOT = Path("data")/ "resumes"` (`resumes.py:26`) is relative and must resolve to `/app/data` in containers.
6. **P0 — Branch protection unverified.** No ruleset evidence; `deploy.yml` pushes `main` → Render with no required-checks proof.
7. **P1 — Scheduler unsafe.** `src/worker/scheduler.py:31-65` single-session loop, commit-per-user, no advisory lock / idempotency key; two replicas or a restart can double-create `search_runs`/jobs/notifications. `tests/test_scheduler_concurrency.py` exists but has no PG/Redis gate.
8. **P1 — Observability unproven.** Sentry/logging/metrics code exists (`src/logging_config.py`, `src/monitoring/`, `src/api/middleware/logging.py`) but there is no release proof that API/scheduler/LLM/doc-gen/DB/auth failures are diagnosable in prod.
9. **Hygiene (P0-adjacent):** `.env`, `careeros.db`/`jobs.db`, `data/facebook_auth.json` present in worktree; `../user_data.json` + `MD_MAHMUDUN_NOBI_*.docx` outside repo contain PII. Verify none are tracked; do not commit secrets.

**What is already implemented (do not rebuild):** FastAPI + SQLAlchemy 2 + single Alembic head `59bda3d505e9`; 4-job CI (backend/frontend/docker/integration); Compose 6-service topology with healthchecks, resource limits, `no-new-privileges`, `cap_drop:ALL`; JWT + Google OAuth + OTP + verified-gate (`src/auth/`, `src/api/deps.py`); 5 LLM providers (`src/ai/providers/`); ~70 test files including `test_resumes.py` (388 lines), `test_alembic_dual_db.py`, `test_e2e_mvp.py`, `test_production.py`, `test_docker_security.py`; fail-fast validators for JWT/SECRET/DATABASE_URL in production.

---

## 2. Current Repository State

### 2.1 Observed facts (verified by read)

| Area | Path | State |
|---|---|---|
| Repo/branches | `Job_apply_agent/` (`origin https://github.com/Nobi004/Job_apply_agent.git`), current `feature/resume-library` tracking `origin/feature/resume-library`; `develop` head `c9b3f49`, `main` head `846cc9c`; wrapper dir NOT a repo | PR #5 unmerged |
| PR #5 diff | `develop...HEAD`: 22 files +1638/-10; commits `1d71013` (bounded read + storage lifecycle), `356bf69` (single-head gate), `57e9595` (pypdf 4.3.1→6.18.1), `3d0cf52`, `b1b6b58`, `662b801`, `2dfd03b`, `da8ee31`, `27585ae`, `1450f2c` | needs atomicity fix |
| CI | `.github/workflows/ci.yml` — `backend` (ruff check + format check + mypy + bandit + pip-audit + pytest), `frontend` (eslint + tsc + build), `docker` (build + import/config/health smoke + frontend build), `integration` (SQLite uvicorn + health + 401 + register/login) | no PG job |
| Docker | `Dockerfile` (py3.11-slim builder→runtime, libreoffice/poppler/curl, non-root `careeros`, `ENTRYPOINT ./entrypoint.sh`, `HEALTHCHECK /health`); `Dockerfile.frontend` + `frontend/Dockerfile` (node20-alpine standalone) | implemented |
| Compose | `docker-compose.yml` — postgres:16-alpine, redis:7-alpine, web:8000, frontend:3000, bot, scheduler; `read_only:true`, `tmpfs /tmp`, healthchecks, `postgres-data` + `app-data` volumes | never clean-tested here |
| Alembic | `alembic.ini` (sqlite default), `alembic/versions/` — single head `59bda3d505e9`; history includes `reconcile/archive` dirs | OK, PG unexercised |
| DB layer | `src/db.py` (SQLite StaticPool vs PG QueuePool+pre_ping, `get_db/get_db_session/init_models/check_db_health`), `src/models/{base,user,resume,application,candidate}.py` | dual-DB code |
| Resume storage | `src/api/routes/resumes.py:26` `DATA_ROOT`, `:35-47` `_read_limited 10MB`, `:134-138` sha256 dedup early-return, `:140-164` tmp→commit→replace (BUG), `:190-205` delete row→commit→unlink, `:208-220` set_primary | edge case present |
| Auth | `src/auth/{tokens,oauth_google,otp}.py`, `src/api/deps.py` (`get_current_user/require_verified`), routes `auth/billing` | implemented |
| Scheduler | `src/worker/scheduler.py` (APScheduler AsyncIO, 5-min tick, per-user commit/rollback), `src/scheduler/*`, `scripts/run_daily.py`, Render cron `0 9 * * *` | no lock |
| Tests | `tests/` ~70 files: `test_resumes.py`, `test_scheduler_concurrency.py`, `test_alembic_dual_db.py`, `test_e2e_mvp.py`, `test_production.py`, `test_db_hardening.py`, `conftest.py` (`asyncio_mode=auto`, JWT test secret) | SQLite-only CI |
| LLM | `src/ai/providers/{ollama,openai,anthropic,litellm,openrouter}.py`, `src/ai/{client,orchestrator,cache}.py`, default `ollama/llama3` | 5 providers, default broken in prod |
| Deploy | `render.yaml` (web `alembic upgrade head && uvicorn`, cron `--search-only`, `job-search-db:starter`), `RENDER_DEPLOY.md`, `.github/workflows/deploy.yml` | Render↔Compose drift |
| Env/config | `.env` EXISTS locally (never cat), `.env.example` (77 lines), `src/config.py` Settings (fail-fast JWT/SECRET/DATABASE_URL/LLM key in prod) | implemented |
| Logging/mon | `src/logging_config.py` (JSON/human, request_id, RotatingFile 10MB×5), `src/api/middleware/logging.py`, `src/monitoring/{sentry_setup,metrics}.py` (prometheus), `src/api/main.py:160` SENTRY_DSN | basic |
| Backup | no `scripts/backup*`, no docs procedure | MISSING |

### 2.2 Inferred risks (need proof, not yet fact)

- Two scheduler replicas likely double-process without constraint/lock — must probe, not assume.
- `read_only:true` + `tmpfs /tmp` may break paths that write outside `/app/data` and `/tmp` — must clean-test.
- Frontend `BACKEND_URL=http://web:8000` baked at `npm run build` may be stale per environment — must verify both topologies.
- Render without disk loses `data/resumes`, cover letters, approval queue — must classify as blocker for doc features if confirmed.

### 2.3 Must-not-rebuild

CI jobs, Dockerfiles, Compose topology, Alembic single head, auth flows, provider clients, existing test suites. Verify and extend; do not rewrite.

---

## 3. Release Gates

| Gate | Current State | Priority | Evidence Needed | Exit Criteria |
|---|---|---|---|---|
| REL-001 storage atomicity | FAIL | P0 | pytest log: new promote-fail + commit-after-promote-fail tests fail-before/pass-after | no orphan row and no orphan file in either failure direction |
| REL-002 PR #5 CI + merge doc | PARTIAL | P0 | CI run URLs/logs on PR + `develop` re-run; migration-head note | lint+format+types+sec+backend+frontend+docker+integration green; merge steps documented; no auto-merge |
| REL-003 hardening branch | NOT VERIFIED | P0 | `git branch --show-current` + base SHA = green `develop` | `chore/production-release-gates` exists, no features |
| REL-004 PG-16 CI | NOT VERIFIED | P0 | Actions log: PG16 service, `alembic upgrade head`, `current==head`, FK/unique checks, lifecycle smoke | required check; SQLite jobs retained |
| REL-005 branch protection | NOT VERIFIED | P0 | ruleset JSON/screenshots + direct-push-reject proof (or exact UI steps if no permission) | PR-only, checks required, no force/delete/direct push; `main` deploy only post-merge |
| REL-006 clean Compose E2E | NOT VERIFIED | P0 | transcript: `down -v` → up → `ps` + `logs` + `alembic current` + health checks + restart persist | 6 svcs healthy, migrations correct, volumes persist, read-only OK |
| REL-007 lifecycle E2E | NOT VERIFIED | P0 | automated run + manual staging script with per-step expected output | register→…→restart→verify all PASS |
| REL-008 scheduler | PARTIAL | P1 | restart + repeat-run + 2-instance probe logs | no invalid dup, or smallest fix merged |
| REL-009 persistence | NOT VERIFIED | P0 | create→restart→verify + recreate-keep-volumes→verify matrix | PG + files + events survive; nothing ephemeral |
| REL-010 backup/restore | FAIL | P0 | `pg_dump` + files tar; destroy→fresh→restore→verify + integrity query | restore proven (backup alone insufficient) |
| REL-011 prod config (OpenRouter) | PARTIAL | P0 | redacted boot proof both topologies; fail-fast demo; no secret in logs | explicit OpenRouter, all required URLs/secrets validated |
| REL-012 prod storage both targets | FAIL | P0 | Compose mount proof + Render disk verdict | paths/perms/capacity/backup proven; Render gap classified |
| REL-013 observability | PARTIAL | P1 | Sentry event + log/metric samples for 8 failure classes | failures diagnosable; no platform build |
| REL-014 staging ledger | NOT TESTED | P0 | PASS/FAIL/NOT TESTED per gate on staging | zero unexplained NOT TESTED on critical path |
| REL-015 RC PR | NOT STARTED | P0 | checklist + P1 disposition | P0=0, CI+PG+migrate+E2E+sched+persist+backup+staging green |
| REL-016 tag/deploy/smoke | NOT STARTED | P0 | tag + smoke log + rollback doc (written pre-release) | smoke green, monitoring window clean |

Status vocabulary only: PASS / FAIL / PARTIAL / NOT VERIFIED / NOT TESTED. Nothing is PASS without a cited artifact.

---

## 4. Detailed Task Breakdown

### REL-001 — Fix PR #5 file/DB edge case
- **Goal:** make resume upload atomic; deletion must not leave inconsistent DB/file state.
- **Current state:** `src/api/routes/resumes.py:140-164` writes `tmp_path`, then `db.add → db.commit → os.replace`. On `os.replace` failure the committed row survives pointing at a never-created `final_path`. `except` only unlinks tmp. No `flush`, no compensating delete. Delete path `:190-205` commits row-delete before `unlink` (orphan file on unlink failure, by design but only warns).
- **Files likely involved:** `src/api/routes/resumes.py` (upload `112-167`, delete `190-205`), `src/models/resume.py:10-31`, `src/api/deps.py:20-30` (`get_db` double-commit note), `tests/test_resumes.py:264-388`, `alembic/versions/5c5673f26731_resume_library.py:19-56`.
- **Implementation steps:**
  1. Reproduce with a failing test that patches `os.replace` to raise `OSError` after `db.commit` would have succeeded; assert row exists but file missing (proves bug).
  2. Reorder to: `write tmp → parse/validate → db.add → db.flush (assign id, no commit) → os.replace(tmp→final) → db.commit`.
  3. `except` on promote failure: `db.rollback(); tmp.unlink(missing_ok=True)`; assert no row survives.
  4. `except` on commit-after-promote failure: `db.rollback(); Path(final).unlink(missing_ok=True)`; assert no orphan file.
  5. Keep sha256 dedup early-return (`:134-138`) unchanged. Resolve `DATA_ROOT` to absolute path honoring `/app/data` mount; keep `mkdir(parents=True, exist_ok=True)`.
  6. Deletion: keep DB-first ordering; ensure `missing_ok=True` + warning preserved; add test that missing file still yields 204 and no 500.
  7. Run `ruff check`, `ruff format --check`, `mypy`, `bandit`, `pytest tests/test_resumes.py -v`.
- **Tests:** existing `test_upload_commit_failure_leaves_no_file`, `test_delete_removes_row_and_file` must keep passing; new `test_promote_failure_leaves_no_row`, `test_commit_after_promote_leaves_no_file`, `test_delete_missing_file_still_204`.
- **Failure cases to deliberately test:** `os.replace` raises (ENOSPC/EACCES/EBUSY); `db.commit` raises after promote; tmp missing on cleanup; final missing on delete; oversize (>10MB) and bad type still 413/415.
- **Exit criteria:** all PR #5 criteria green: storage edge tests pass, lint+format+types+sec+backend+frontend+docker+integration pass.
- **Dependencies:** none (first).
- **Priority:** P0. **Complexity:** S.

### REL-002 — Merge PR #5 → develop (doc + verify, no auto-merge)
- **Goal:** land `feature/resume-library` safely.
- **Current state:** branch tracking `origin/feature/resume-library`, ~22 files ahead of `develop`; `develop` head `c9b3f49`.
- **Files:** `.github/workflows/ci.yml`, `alembic/versions/5c5673f26731*`, `CHANGELOG.md` if used.
- **Steps:** 1) confirm REL-001 merged to PR branch + full CI green (record run URLs); 2) list required status checks; 3) note migration implication (new tables `resumes`, `application_documents.source_resume_id`, single head `59bda3d505e9` — plain `upgrade head`, no history rewrite); 4) merge `feature/resume-library → develop` only on explicit instruction (via PR, not direct push); 5) re-run CI on `develop`, record new head SHA.
- **Tests:** CI green on PR and on `develop`.
- **Failure cases:** CI flake, head mismatch, merge conflict with `develop`.
- **Exit:** merge doc (checks, migration note, post-merge SHA, CI links) complete.
- **Dependencies:** REL-001. **Priority:** P0. **Complexity:** S.

### REL-003 — Create `chore/production-release-gates` from green develop
- **Goal:** isolated hardening branch with zero features.
- **Steps:** `git fetch origin; git checkout develop; git pull; git checkout -b chore/production-release-gates` at green SHA; push with `-u origin`; enforce branch scope (release gates only; reject feature commits in review).
- **Exit:** branch exists at green `develop`, scope note recorded.
- **Dependencies:** REL-002. **Priority:** P0. **Complexity:** XS.

### REL-004 — PostgreSQL 16 CI gate (highest priority)
- **Goal:** production-parity gate; SQLite behavior must not be trusted for PG semantics.
- **Current state:** `integration` job SQLite-only; `alembic.ini` SQLite default; PG code path (`src/db.py` QueuePool) unexercised in CI.
- **Files:** `.github/workflows/ci.yml` (new `postgres-integration` job), `alembic.ini`, `alembic/env.py`, `src/db.py`, `tests/test_alembic_dual_db.py`, `tests/test_user_job_unique.py`, `tests/test_job_repo_idempotent.py` (if present).
- **Steps:**
  1. Add job `postgres-integration` (runs on PR + `develop` + hardening branch): `services: postgres:16` with `POSTGRES_USER/PASSWORD/DB`, healthcheck `pg_isready`.
  2. Set `DATABASE_URL=postgresql://...` ; run `alembic upgrade head`; assert exactly one head (`alembic heads` count==1) and `alembic current == head`.
  3. Boot API (`uvicorn src.api.main:app`), wait `/health`, then scripted smoke: register → login → authed `GET /resumes` → upload resume (multipart) → retrieve → create/discover job → ATS/match call → verify 200s. Use ephemeral test user + redacted logs.
  4. Assert PG FKs exist (resumes.user_id, application_documents.source_resume_id), uniqueness enforced (duplicate user/job or resume sha256 per user rejected), transaction rollback on failure (no partial rows).
  5. Keep SQLite jobs untouched (fast + parity).
- **Tests:** new job must fail the PR if migrate or smoke fails.
- **Failure cases:** stale head, empty-DB migrate fail, FK missing, unique not enforced, SQLite-only SQL (e.g., `LIKE` vs `ILIKE`, JSON ops) breaking on PG.
- **Exit:** PG job required and green; evidence log attached to release PR.
- **Dependencies:** REL-003. **Priority:** P0. **Complexity:** M.

### REL-005 — Branch protection (develop + main)
- **Goal:** CI is the merge gate; no direct pushes.
- **Current state:** no ruleset evidence; solo-dev so human approval optional.
- **Files:** `.github/workflows/*` (required-check names), `docs/release/BRANCH_PROTECTION.md` (new, UI steps + API alternative).
- **Steps:** 1) inspect current rules via API/UI (`gh api repos/{owner}/{repo}/rulesets` if permitted); 2) create rulesets: `develop` (PR required, required checks = backend+frontend+docker+integration+postgres-integration, up-to-date where appropriate, no force/delete); `main` (PR, all release checks, no direct push/force/delete, deploy only post-merge); 3) prove with a rejected direct-push attempt (screenshot/log); 4) if permission denied, write exact UI path: Repo → Settings → Branches/Rulesets → New branch ruleset → Bypass list (none/owner-only) → Target `develop`,`main` → check "Require PR", "Require status checks", "Block force pushes", "Delete branch on merge" off, etc.
- **Exit:** protection active or exact steps documented + check names pinned.
- **Dependencies:** REL-004 (need PG check name). **Priority:** P0. **Complexity:** S.

### REL-006 — Clean Docker Compose E2E
- **Goal:** prove the stack boots from zero and survives restart.
- **Files:** `docker-compose.yml`, `Dockerfile`, `Dockerfile.frontend`/`frontend/Dockerfile`, `entrypoint.sh`, `alembic.ini`.
- **Steps:** 1) `docker compose down -v` (do not reuse local DB); 2) `docker compose up -d --build postgres redis` wait healthy; 3) `up -d --build web frontend scheduler` (+`bot` only if Telegram token present; else document skipped); 4) verify: `docker compose ps`, per-service `logs --tail`, `alembic current` inside `web`, `curl /health`, frontend `curl :3000` + browser/API-URL check, `pg_isready` + `redis-cli ping` from inside network, volume mounts (`/app/data` writable, PG data present), `read_only` services still functional (`/tmp` tmpfs usable); 5) restart stack (`restart` or `down` without `-v` + `up`), re-verify data present.
- **Tests:** healthchecks green, migration head correct, restart persistence.
- **Failure cases:** missing `POSTGRES_PASSWORD`/`JWT_SECRET_KEY` env (expected fail-fast), CORS mismatch, read-only write outside `/app/data`+`/tmp`, frontend `BACKEND_URL` stale.
- **Exit:** transcript of `ps`/`logs`/`alembic current`/healthchecks + restart proof attached.
- **Dependencies:** REL-003 (REL-004/005 may run in parallel). **Priority:** P0. **Complexity:** M.

### REL-007 — Full business lifecycle E2E
- **Goal:** prove a real user journey, not just health/login.
- **Steps (minimum):** register → verification path (if applicable) → login → profile/candidate setup → upload resume → parse → confirm-import → set primary → create/import/discover job → ATS/match → recommend/select resume → create application → generate artifacts (cover letter/docs if supported) → update application state → restart services → verify persistence.
- **Files:** `src/api/routes/{auth,resumes,ats,applications,jobs,profile}.py`, `frontend/src/app/(dashboard)/{resumes,applications}/*`, `tests/test_e2e_mvp.py` (extend or add `tests/test_release_lifecycle.py`).
- **Steps:** automate where practical (pytest E2E against Compose PG); for manual remainder write `docs/release/STAGING_E2E_SCRIPT.md` with exact commands, payloads, and expected outputs per step.
- **Failure cases:** parse fallback (LLM down), ATS scoring fail, artifact gen fail, state transition invalid, data missing post-restart.
- **Exit:** per-step PASS recorded; automation committed.
- **Dependencies:** REL-006. **Priority:** P0. **Complexity:** M.

### REL-008 — Scheduler robustness
- **Goal:** restart-safe, idempotent, concurrency-characterized.
- **Current state:** `src/worker/scheduler.py:31-65` loops due users in one session; `session.commit` per user; no lock/idempotency key visible.
- **Files:** `src/worker/scheduler.py`, `src/scheduler/{job_scheduler,personalized_scheduler,jobs}.py`, `src/search/service.py` (`get_due_users/run_for_user`), `tests/test_scheduler_concurrency.py`, `scripts/run_daily.py`.
- **Steps:** 1) restart test: start → allow tick → SIGTERM → restart → assert no invalid duplicate `search_runs`/jobs/notifs; 2) idempotency: run same tick twice, assert no dup jobs/runs/apps/notifs/events unless explicitly allowed; 3) concurrency probe: run two scheduler containers briefly, observe whether constraints/locks/transactions prevent double processing; 4) smallest fix only if unsafe (e.g., unique `(user_id, scheduled_for)` + `IntegrityError` catch, or PG advisory lock, or `SELECT ... FOR UPDATE SKIP LOCKED`); no distributed-scheduler rebuild.
- **Exit:** report (safe / fixed / limitation + follow-up issue) + tests green on PG.
- **Dependencies:** REL-006. **Priority:** P1 (P0 if dup causes data corruption in E2E). **Complexity:** M.

### REL-009 — Persistence verification
- **Goal:** important state survives restart and container recreation.
- **Matrix:** PG data; `data/resumes/*`; generated docs/cover letters; events/domain events; candidate/app/job rows; scheduler metadata; any local file artifacts.
- **Steps:** seed known records+files → `docker compose restart` → verify rows+files → `docker compose down` (keep volumes) + `up -d` → verify again → `grep -r "data/" src --include=*.py` to flag writes outside mounted `/app/data`.
- **Failure cases:** file written to ephemeral layer, PG volume mis-mounted, `DATA_ROOT` relative resolving outside volume.
- **Exit:** matrix all PASS with IDs/hashes cited.
- **Dependencies:** REL-006. **Priority:** P0. **Complexity:** S.

### REL-010 — Backup and restore (restore is the gate)
- **Goal:** reproducible DR, not just a dump file.
- **Current state:** missing; implement from scratch, small and auditable.
- **Files (new):** `scripts/backup.sh` (`pg_dump --format=custom` + `tar -czf` of `/app/data`), `scripts/restore.sh` (drop/create DB + `pg_restore` + tar extract + `alembic upgrade head` verify), `docs/release/BACKUP_RESTORE.md`.
- **Steps:** seed known test data (record IDs + `sha256sum` of files) → backup DB+files → destroy (`down -v` on a throwaway env) → fresh env → restore DB + files → start app → verify rows + file hashes + FK integrity query → record timings/sizes.
- **Failure cases:** version mismatch `pg_dump`/`pg_restore`, partial tar, restored app references missing files, constraint violations post-restore.
- **Exit:** full destroy→restore log green; procedure runnable by another engineer.
- **Dependencies:** REL-009. **Priority:** P0. **Complexity:** M.

### REL-011 — Production configuration validation (OpenRouter explicit)
- **Goal:** fail fast with helpful errors; never silently degrade; never leak secrets.
- **Current state:** defaults to ollama with no service; Render sets no LLM vars; validator gap for `OPENROUTER_API_KEY`.
- **Files:** `src/config.py:53-62,123-133`, `src/api/routes/resumes.py:67-91`, `docker-compose.yml:77-80`, `render.yaml:20-31`, `frontend` env (`NEXT_PUBLIC_API_URL`, `BACKEND_URL`), `.env.example`.
- **Steps:** 1) set explicit prod/staging: `LLM_PROVIDER=openrouter`, `LLM_MODEL` (pin, e.g. per team choice), `OPENROUTER_API_KEY` (secret, `sync:false` on Render); 2) extend `validate_llm_api_key` to require `OPENROUTER_API_KEY` (or `LLM_API_KEY`) when `provider in {openrouter,litellm}` in production and to reject `provider=ollama` in production unless `OLLAMA_BASE_URL` is explicitly reachable (dial check or explicit allowlist flag); 3) validate `DATABASE_URL` (PG, no sqlite in prod), `REDIS_URL`, `JWT_SECRET_KEY`/`SECRET_KEY`, Google OAuth, Telegram, `CORS_ORIGINS`/`FRONTEND_URL`/frontend-backend URLs, storage paths, Sentry DSN, env flags; 4) boot both topologies with redacted config dump (`*_KEY`/`*_SECRET`/`*_TOKEN` masked) and assert no secret in logs (`grep -i "sk-\|key=" logs` negative check).
- **Failure cases:** missing key (must 4xx/startup-error, not silent local fallback), wrong CORS (frontend blocked), baked `BACKEND_URL` stale.
- **Exit:** both targets boot with OpenRouter; fail-fast demonstrated (negative test: unset key → clear error).
- **Dependencies:** REL-003 (parallel with REL-004/005). **Priority:** P0. **Complexity:** S.

### REL-012 — Production storage verification (both targets)
- **Goal:** prove where files live, survive, and back up — per target.
- **Files:** `src/api/routes/resumes.py:26`, `src/config.py:193` (`get_resumes_dir`), `docker-compose.yml:91-92`, `render.yaml` (disk absence), `docs/release/STORAGE.md` (new).
- **Steps (Compose):** assert mount `app-data:/app/data`, write/read as `careeros` user, check perms/quota, restart+recreate persistence, backup inclusion. **(Render):** confirm whether a persistent disk is attached; if none, classify as **release blocker for resume/doc features** on Render (options: attach disk, or scope Render release to non-file features with explicit warning — team decision, documented). Do not build S3 now; document future `StorageBackend(LocalPersistentStorage|S3CompatibleStorage)` interface sketch in `STORAGE.md`.
- **Exit:** per-target verdict + evidence; blocker explicitly GO/NO-GO input.
- **Dependencies:** REL-006, REL-011. **Priority:** P0. **Complexity:** M.

### REL-013 — Observability (diagnosable, not elaborate)
- **Goal:** prod failures are findable within minutes.
- **Files:** `src/logging_config.py`, `src/api/middleware/logging.py`, `src/monitoring/{sentry_setup,metrics}.py`, `src/api/main.py:160`, Compose log options.
- **Steps:** verify coverage for: API 5xx, scheduler exception, unhandled exception, LLM call fail, doc-gen fail, DB fail, auth/security event, health degradation. Trigger each in staging (or fault-injected test), capture Sentry issue + JSON log line (request_id/user_id) + metric/counter. Set minimal alert (Sentry alert or log-based) for error-rate/5xx + scheduler-fail; document where to look (URLs, queries) in `docs/release/OBSERVABILITY.md`.
- **Exit:** sample artifacts linked; on-call can diagnose without code dive.
- **Dependencies:** REL-006. **Priority:** P1. **Complexity:** S.

### REL-014 — Staging (prod-like) + ledger
- **Goal:** rehearse release on prod-like env.
- **Spec:** PG (same major 16) + Redis + prod-style secrets + OpenRouter + persistent files + real `alembic upgrade head` + same backend/frontend topology + HTTPS if practical.
- **Files (new):** `docs/release/STAGING.md` (topology, env parity table, deploy steps), `docs/release/STAGING_E2E_SCRIPT.md` (from REL-007), `docs/release/STAGING_LEDGER.md` (PASS/FAIL/NOT TESTED per gate).
- **Steps:** deploy staging → run REL-006→013 subset → record ledger; any NOT TESTED on critical path must be explained or block.
- **Exit:** ledger complete; critical path all PASS.
- **Dependencies:** REL-006→013. **Priority:** P0. **Complexity:** M.

### REL-015 — Release PR `develop → main`
- **Goal:** merge an already-tested RC; introduce zero features.
- **Steps:** open PR `develop → main` with gate-evidence links (CI+PG runs, Compose transcript, scheduler/persist/backup logs, staging ledger, config/storage verdicts); verify checklist §6; disposition P1s (fixed or accepted with reasoning + follow-up issue); obtain approval (solo-dev: self-review + CI-green suffices per answers, but record reviewer); merge only on explicit instruction.
- **Exit:** P0=0, all gates PASS/PARTIAL-accepted, PR approved.
- **Dependencies:** REL-014. **Priority:** P0. **Complexity:** S.

### REL-016 — Tag, deploy verify, smoke, rollback
- **Goal:** safe production cutover with a way back.
- **Steps (pre-merge):** write `docs/release/ROLLBACK.md` (previous SHA/tag, DB restore point via REL-010, reverse-migration policy — never rewrite history; forward-fix preferred —, traffic/Render rollback steps, data-loss windows). **(post-approval):** merge → semver tag (e.g., `v7.1.0-rc.1` → `v7.1.0`; repo currently at `v7.0.1`) → deploy → smoke: health, auth (register/login/verified), DB write/read, frontend load, resume upload/download, app workflow, OpenRouter call, scheduler tick, persistent file re-read → tail logs/errors during burn-in → record results.
- **Failure cases:** smoke fail → execute ROLLBACK.md (no improvisation).
- **Exit:** smoke green + monitoring window clean + rollback doc exists.
- **Dependencies:** REL-015. **Priority:** P0. **Complexity:** S.

---

## 5. Execution Order

```text
REL-001 (storage fix)
  ↓
REL-002 (PR#5 → develop, re-verify) → green develop
  ↓
REL-003 (hardening branch)
  ↓
┌→ REL-004 (PG CI) ──────────────┐
├→ REL-005 (protection) ─────────┤
├→ REL-011 (config/OpenRouter) ──┤→ REL-006 (clean Compose E2E) → REL-007 (lifecycle)
└→ REL-013 (observability prep) ─┘         ↓
                              ┌→ REL-008 (scheduler) ─┐
                              ├→ REL-009 (persistence) ┴→ REL-010 (backup/restore)
                              └→ REL-012 (storage both targets) ─┘
                                            ↓
                              REL-013 (prove) → REL-014 (staging ledger)
                                            ↓
                              REL-015 (RC PR) → REL-016 (tag/deploy/smoke)
```

Parallelizable: REL-004/005/011/013-docs after REL-003; REL-008/009/012 after REL-006; REL-010 after REL-009. Sequential gates: REL-001→002→003; REL-006→007; REL-014→015→016. Estimated complexity order (no time estimates): XS: REL-003; S: REL-001/002/005/009/011/013/015/016; M: REL-004/006/007/008/010/012/014.

---

## 6. Release Checklist

```markdown
- [ ] REL-001 promote-fail leaves no row; commit-after-promote-fail leaves no file
- [ ] PR #5 CI green (lint+format+types+sec+backend+frontend+docker+integration)
- [ ] PR #5 merged to develop; develop CI re-green; head SHA recorded
- [ ] chore/production-release-gates cut from green develop
- [ ] PostgreSQL 16 CI green; fresh-migrate verified; single head verified
- [ ] FK + uniqueness + transaction semantics verified on PG
- [ ] develop protected; main protected; direct-push rejected (or UI steps doc)
- [ ] Compose clean E2E passed (ps/logs/alembic current/health transcript)
- [ ] Restart persistence passed; read-only constraints verified
- [ ] Full lifecycle E2E passed (register→…→restart→verify)
- [ ] Scheduler restart test passed; idempotency verified
- [ ] Scheduler 2-instance probe done; fix or limitation documented
- [ ] Persistence matrix passed (PG+files+events across recreate)
- [ ] Backup created; destructive restore proven; integrity verified
- [ ] OpenRouter explicit both targets; fail-fast proven; no secret leakage
- [ ] CORS/frontend-backend URLs verified both targets
- [ ] Storage verified Compose; Render disk verdict classified
- [ ] Observability verified (8 failure classes diagnosable)
- [ ] Staging ledger complete (no unexplained NOT TESTED on critical path)
- [ ] P0 count = 0; P1s fixed or accepted with reasoning + issues filed
- [ ] RC PR approved; tag created; prod smoke green; rollback doc ready
```

---

## 7. Release Decision Framework

- **GO:** every P0 exit met with linked artifact; staging critical path all PASS; REL-016 smoke green; rollback doc exists; secrets clean. Merge/tag/deploy may proceed on explicit instruction.
- **CONDITIONAL GO:** only non-critical accepted risks remain (e.g., P1 scheduler limitation with mitigation + filed follow-up; minor observability gap with manual runbook). Each needs owner, mitigation, and issue link. No P0 may be conditionally waived.
- **NO-GO:** any P0 open; any unexplained NOT TESTED on critical path; restore unproven; storage gap unclassified; secret/PII in logs or repo; migration head mismatch; PG CI red.

---

## Appendix — Commands & pointers (evidence recipes)

```bash
# branches/heads (Windows PowerShell: use git diff --stat, Select-String instead of grep where noted)
git branch --show-current
git log --oneline -8
git status --short --branch
git diff develop...feature/resume-library --stat
# alembic (inside .venv or container)
alembic heads
alembic current
alembic upgrade head
# PG service (CI) — postgres:16, pg_isready -U careeros
# compose clean E2E
docker compose down -v
docker compose up -d --build
docker compose ps
docker compose logs --tail=200 web scheduler postgres
docker compose exec web alembic current
curl -sf http://localhost:8000/health
curl -sf http://localhost:3000/
# backup/restore (scripts to be added)
scripts/backup.sh ./backups/rel-<date>
scripts/restore.sh ./backups/rel-<date>
```

Key paths index: `.github/workflows/ci.yml`, `.github/workflows/deploy.yml`, `docker-compose.yml`, `render.yaml`, `Dockerfile`, `Dockerfile.frontend`, `frontend/Dockerfile`, `entrypoint.sh`, `alembic.ini`, `alembic/versions/`, `src/config.py`, `src/db.py`, `src/api/deps.py`, `src/api/main.py`, `src/api/routes/resumes.py`, `src/models/resume.py`, `src/worker/scheduler.py`, `src/scheduler/`, `src/ai/providers/`, `src/logging_config.py`, `src/monitoring/`, `tests/test_resumes.py`, `tests/test_scheduler_concurrency.py`, `tests/test_alembic_dual_db.py`, `tests/test_e2e_mvp.py`.

---

```text
Current release confidence: 35/100

P0 blockers:
- REL-001 resume atomicity (verified: src/api/routes/resumes.py:159-163)
- REL-004 no PG CI (integration is SQLite-only)
- REL-010 backup/restore missing (no scripts, no proof)
- REL-011 OpenRouter default-broken (ollama default, no service; validator gap)
- REL-012 Render-vs-Compose storage drift (Render: no disk/Redis/services)

P1 blockers:
- REL-008 scheduler no lock/idempotency proof
- REL-013 observability unproven in prod
- Deploy CORS/URL drift (localhost vs vercel/onrender; BACKEND_URL baked at build)
- Secrets/PII hygiene (.env/DBs in worktree — verify untracked)

Recommended immediate next task:
REL-001 — PR #5 storage atomicity fix

Reason:
Verified orphan-row-on-os.replace-fail corrupts user data and invalidates every downstream gate; smallest fix unblocks the entire sequence.
```
