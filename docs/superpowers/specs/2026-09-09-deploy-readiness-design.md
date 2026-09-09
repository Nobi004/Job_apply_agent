# Deploy-Readiness Minimal Surgical Fix — Design Spec (Approach A)
## Job Apply Agent v0.1.1 — Make the Project Fully OK to Run & Deploy

**Date:** 2026-09-09
**Author:** OpenCode + MD. MAHMUDUN NOBI (pair)
**Status:** Approved (Architectural brainstorming, 5 sections approved)
**Decision:** **Approach A — Minimal Surgical** (answers: scope `a` minimal + Render `a2` Render web-only + Vercel frontend + `a` allowlist `!frontend/package-lock.json` + dual-DB `sqlite local + postgres prod`)
**Spec Type:** Architectural fix spec (precedes `writing-plans` implementation plan)
**Repo:** `D:\End to End projects\job apply\Job_apply_agent` branch `develop` → `feature/JAA-MVP-deploy-readiness` → `main`
**MVP Reference:** `Job_apply_agent/Job Apply Agent — Personalized Job Discovery MVP.md` (§32 Security, §§30–31 Data Model)

---

## 1. Purpose & Success Criteria

### 1.1 Problem
Spike audit (2026-09-09, 3 parallel read-only audits) concluded **local SQLite demos OK, clean-clone + Docker + `alembic upgrade head` + Render deploy BLOCKED** on 5 BLOCKERs. Without fix, fresh Postgres on Render `job-search-db` (`render.yaml:44`) cannot migrate, Docker `frontend` `npm ci` fails on clean clone, and import-time `JWT_SECRET_KEY` guard `src/auth.py:15` crashes `uvicorn src.api.main:app` `src/api/main.py:46`.

### 1.2 Goal
Make `git clone → alembic upgrade head` + `docker build`/`docker compose up` + `Render web` + `Vercel frontend` demonstrably green with the **smallest safe diff**, preserving legacy `jobs` `alembic/versions/001_initial.py:68` table (no DROP), preserving dual-DB topology, and assuming an empty prod Postgres (clean assume).

### 1.3 Success Gate (Done)
All MUST pass before `git tag -s v0.1.1-deploy-readiness`:
```
[ ] git clone --depth 1 + alembic upgrade head on fresh Postgres (docker-compose careeros:careeros) — head = c8d9… + XXX, no "table contacts already exists"
[ ] docker build -f Dockerfile.frontend on clean clone — npm ci hits frontend/package-lock.json (tracked) and succeeds
[ ] docker compose up — postgres pg_isready + web curl -f http://localhost:8000/health + frontend curl http://localhost:3000/
[ ] Render web deploy — build = pip install -r requirements.txt only, start = alembic upgrade head && uvicorn --workers 1 --port $PORT, env JWT_SECRET_KEY/ENVIRONMENT/CORS_ORIGINS present, /health READY, Vercel frontend NEXT_PUBLIC_API_URL reaches Render
[ ] gitleaks detect + detect-secrets baseline clean; two-user INSERT same URL → single jobs_v2 + two user_job_states with Unique(user_id,job_id)
[ ] python -m py_compile src/main.py src/api/main.py alembic/env.py pass
```
Out-of-scope hidden complexity upgrades path (no PersonalizedSearchService `src/search/service.py:1`, no fit_scorer `src/matching/fit_scorer.py:47` weight change `v0.2` — deferred to Sprint S1 hardening).

---

## 2. Architecture & Topology (Dual-DB + Render+Vercel)

```
Local (SQLite) ──────────────────────────────────────────────────────────┐
  python -m src.main:71 --→ src/db.py:51 StaticPool ─→ data/careeros.db ─→ init_models() (guarded: if "sqlite" in DATABASE_URL)
  uvicorn src.api.main:app:46 :8000 (src/api/main.py:95 if sqlite: init_models else Alembic)           │
  frontend npm run dev:6 :3000 NEXT_PUBLIC_API_URL=/api → next.config.js:4 rewrite /api/:path* → BACKEND_URL=http://localhost:8000 → src/api/routes/auth.py:16

Docker (Postgres prod-parity) ──────────────────────────────────────────┤
  docker-compose.yml:83 postgres:16 careeros:careeros:5432 pg_isready healthcheck               │
           redis:7 ping                                                                  │
           web: build . → entrypoint.sh:5 alembic upgrade head → uvicorn :8000 --workers 1 --limit-concurrency 100  depends_on: service_healthy
           frontend: Dockerfile.frontend:7 COPY frontend/package-lock.json → npm ci → next build (standalone:3) :3000
           bot / scheduler: python -m src.telegram_bot / src.worker.scheduler:102 (guarded)

Render + Vercel (Production) ───────────────────────────────────────────┤
  render.yaml:1 web only (A2) — DATABASE_URL fromDatabase job-search-db:44                         │
           buildCommand: pip install -r requirements.txt (no root npm install)                       │
           startCommand: alembic upgrade head && uvicorn src.api.main:app --host 0.0.0.0 --port $PORT --workers 1
           envVars: JWT_SECRET_KEY sync:false (src/auth.py:15 guard), SECRET_KEY, ENVIRONMENT production (src/api/main.py:64 docs_url=None:129), CORS_ORIGINS https://<vercel>.vercel.app (src/config.py:45 / src/api/main.py:141), BACKEND_URL optional
  Vercel frontend: NEXT_PUBLIC_API_URL=https://<render-web>.onrender.com + BACKEND_URL rewrites (frontend/next.config.js:4)
```

`alembic.ini:4` default `sqlite:///data/careeros.db` overridden by `alembic/env.py:47` `DATABASE_URL` in prod. Dual-DB invariant: `sqlite` → `create_all`, `postgresql` → `alembic` only.

---

## 3. Components & Data Flow (Minimal Diff, 5 BLOCKERs)

### 3.1 Alembic & Migrations (BLOCKER #1)

**Root cause:** `001_create_phase1_tables_old.py:12` `revision="001"` vs `001_initial.py:14` `revision="001_initial"` both `down_revision=None`; merge `eafc90fcc5bc_merge_heads.py:13` (down `('001_initial','005')`) replays `contacts` DDL twice (`001:236` `LastContactedAt` vs `001_initial:101` auth schema) → `table contacts already exists`. Missing `DomainEvent` import `alembic/env.py:18`.

**Fix (in-place, no revision ID change, low risk):**
- `alembic/versions/001_initial.py:68/101`: wrap `op.create_table('jobs'/'contacts', ...)` with `checkfirst=True`-equivalent guard: use `bind = op.get_bind(); table_exists = bind.dialect.has_table(...)` or simpler `op.create_table(..., checkfirst=True)` where Alembic >=1.13 supports it; else `try: create except OperationalError "already exists": pass`. Preserves history `001 → 005 → eafc90(001_initial,005) → 53004b → 215b → a1b2 → b7c8 → c8d9` head.
- `alembic/env.py:18`: add `from src.models.event import DomainEvent` so `Base.metadata` `target_metadata` `c8d9…` `domain_events` not mis-detected as DROP on next `alembic revision --autogenerate`.
- New migration single file `alembic/versions/XXX_add_fk_and_unique.py` (see 3.3) with `checkfirst` for engine `sqlite` vs Postgres `CASCADE`.

### 3.2 Render Deploy (BLOCKER #2)

**Root cause:** `render.yaml:8` omits `JWT_SECRET_KEY`/`SECRET_KEY`/`ENVIRONMENT`/`CORS_ORIGINS`/`REDIS_URL` — `src/auth.py:15` import-time `RuntimeError`, `src/api/main.py:64` `environment=="production"` guard mismatched; `buildCommand:6` `pip+npm install` at root installs `package.json:10` `docx` only (not `frontend`); `startCommand:7` `uvicorn --workers 4` OOM on starter + never runs `alembic upgrade head` (bypasses `entrypoint.sh:5`); `healthCheckPath` unset.

**Fix (A2 single web):**
- `render.yaml:6` `buildCommand`: `pip install -r requirements.txt`
- `render.yaml:7` `startCommand`: `alembic upgrade head && uvicorn src.api.main:app --host 0.0.0.0 --port $PORT --workers 1 --limit-concurrency 100 --timeout-keep-alive 120` (parity `Dockerfile:63`; `--workers 1` not 4).
- `render.yaml:8` `envVars`: `JWT_SECRET_KEY: sync:false`, `SECRET_KEY: {fromDatabase:false}`, `ENVIRONMENT: {value: production}`, `CORS_ORIGINS: {value: https://<vercel>.vercel.app,https://careeros.app}`, `BACKEND_URL: {value: https://<render-web>.onrender.com}` plus keep `DATABASE_URL: fromDatabase: job-search-db:44`. Add `healthCheckPath: /health` `src/api/routes/health.py:21`.

### 3.3 Data-Layer FK & Unique (BLOCKER #3)

**Root cause:** `src/models/job.py:45` nullable global `user_id` no FK + `url unique:50` → concurrent second `INSERT same URL` raises `IntegrityError` instead of two `UserJobState`; `src/models/user_job_state.py:16` missing `UniqueConstraint(user_id,job_id)` → duplicate rows; `src/models/networking.py:21` `Contact.user_id` + `FollowUpSchedule.user_id` + `Outcome.user_id` + `Policy.user_id` all no FK → orphan PII on `DELETE user`.

**Fix (one migration `XXX_add_fk_and_unique.py`):**
- `src/models/user_job_state.py:16`: add `__table_args__ = (UniqueConstraint('user_id','job_id', name='uq_user_job'),)` keeps `user_id FK users.id CASCADE index=True`.
- Migration creates same `uq_user_job` handling dialect: `if bind.dialect.name=='sqlite': create_unique_constraint` with `sqlite` `has_table` check; `else: ALTER TABLE user_job_states ADD CONSTRAINT uq_user_job UNIQUE(user_id,job_id)`.
- FKs `CASCADE/SET NULL`: `contacts.user_id → users.id CASCADE` (`networking.py:21`), `followup_schedules.user_id → users.id CASCADE`, `outcomes.user_id → users.id SET NULL`, `policies.user_id → users.id CASCADE` — match `Application:100`/`CandidateProfile:23`. Enable `pragma foreign_keys=ON` for SQLite in migration path. Empty prod DB assumption (confirmed Clarifying 4/4) — no backfill; local `data/careeros.db` stays SQLite-only.

`jobs_v2.url:50` **stays** `unique=True`; `src/repositories/job_repo.py:1` `ON CONFLICT DO NOTHING` + `try IntegrityError rollback` already handles dup.

### 3.4 Hardcoded PII (BLOCKER #4)

**Root cause:** `src/apply/cover_letter.py:10,28` literal `mdmnb435@gmail.com / +880 1913-619685 / Dhaka`.

**Fix:** Template signature from `CandidateProfile` `src/candidate/evidence_store.py:33` `get_or_create_profile(email)` fields `name/email/phone/location`; fallback to `load_config()["user"]` only if `EvidenceStore` empty. Removes literal; `resume.config.infosys.js:6` stays example but not deployed.

### 3.5 Frontend Lockfile & Ignored Deploy File (BLOCKER #5)

**Root cause:** `frontend/package-lock.json` tracked locally but `git ls-files` empty due to `.gitignore:51` global `package-lock.json`; `Dockerfile.frontend:7` `COPY frontend/package-lock.json*` + `RUN npm ci` fails on clean clone; `render.yaml` ignored `.gitignore:92`.

**Fix:** `.gitignore:51` → change to `package-lock.json` at root only semantics: keep line `package-lock.json` but add immediately after `!frontend/package-lock.json`. `git add -f frontend/package-lock.json render.yaml` (removes `render.yaml:92` line). `Dockerfile.frontend:7` stays `npm ci` reproducible.

### 3.6 Low-Risk Guards (part of minimal)

- `src/main.py:29`: guard `init_models()` as `if "sqlite" in os.getenv("DATABASE_URL","sqlite"):` (parity `src/worker/scheduler.py:102`, `src/api/main.py:95`).
- `src/telegram_bot.py:441` if still `localhost:5000` (spike WARN) — deferred; not part of BLOCKER 5-scope but guard via `FRONTEND_URL` env if trivial.

---

## 4. Error Handling & Retry

- Scrapers `BaseScraper:23` `max_retries=3` + `exponential backoff` + `429 Retry-After` + `30s` + `get_random_ua()` **preserved**. `Aggregator health:27` `status ok/error + jobs_found` → `SearchRun.status=partial` (§35), Telegram `src/alerts/telegram.py:9` `5/7 sources … still X` digest.
- Alembic `OperationalError "already exists"` now swallowed via `checkfirst`.
- `IntegrityError` on `jobs_v2.url:50` now `rollback + return existing.id`.
- Secrets fail-fast kept: missing `JWT_SECRET_KEY` → `RuntimeError` at `src/auth.py:15` import + validated in `src/config.py:83`.
- Frontend proxy `next.config.js:4` `BACKEND_URL || localhost:8000` + `frontend/src/lib/api.ts:1` `AbortController 30s` + `401 → /login`.

---

## 5. Testing & Verification

**Unit** (`tests/conftest.py:5` `JWT_SECRET_KEY=test-secret` `setdefault` keeps `auth:15` alive):
- `test_alembic_dual_db.py`: `DATABASE_URL` sqlite vs postgres → `alembic upgrade head` idempotent, `DomainEvent` in metadata.
- `test_job_repo.py`: `INSERT same URL` second returns existing `id` not raise.
- `test_user_job_state.py`: `Unique(user_id,job_id)` enforced — dup raises `IntegrityError` or `ON CONFLICT` times_seen+1.

**Integration:**
- `python -m py_compile src/main.py src/api/main.py alembic/env.py`
- `alembic upgrade head` on fresh Postgres `docker-compose pg:5432 pg_isready` → head `c8d9… + XXX`
- `docker build -f Dockerfile.frontend` clean clone → `npm ci` hits lockfile → `next build` `standalone:3` pass

**Contract/E2E:** `frontend/src/lib/api.ts:1` → `/auth/login` → Next rewrite `/api→BACKEND_URL` → `src/api/routes/auth.py:16` `5/900s` rate-limit → JWT `src/api/deps.py:28`; `GET /health` `src/api/routes/health.py:21` + `GET /ready` DB+Redis.

**Secret scan:** `gitleaks detect --source . --verbose` + `detect-secrets audit .secrets.baseline:1` clean; two-user `INSERT same URL` as above.

---

## 6. Deployment & Migration Order (Rollback)

1. Branch `feature/JAA-MVP-deploy-readiness` from `develop` (current `develop` head `4ee7ff7`).
2. Hygiene: `.gitignore` allowlist + `git add frontend/package-lock.json render.yaml` + `alembic/env.py` import + `cover_letter.py` PII + `src/main.py` guard.
3. Migrations: edit `001_initial` checkfirst + `XXX_add_fk_and_unique.py` single migration.
4. `render.yaml` build/start/envVars + `healthCheckPath`.
5. Verify: `docker build Frontend` clean-clone `npm ci` green; `docker-compose up` `pg_isready` → `curl -f http://localhost:8000/health` (`Dockerfile:59`) + `http://localhost:3000/`; `gitleaks`; two-user dedup assert.
6. PR `develop → main`, `ci.yml` `security+test+lint+docker+alembic` green → `git tag -s v0.1.1-deploy-readiness`.

**Rollback:** `alembic downgrade -1` removes `XXX` unique/FKs only; `checkfirst` edits non-reversible but idempotent; Render revert `startCommand` without `alembic upgrade head`.

---

## 7. Open Items & Assumptions (Captured from Clarifying Q&A)

- **Scope `a` minimal** — no `PersonalizedSearchService` `src/search/service.py:1`/`SearchStrategy` `strategy.py:1`/`fit_scorer` weight change `v0.2` in this fix.
- **Render `a2` single web + Vercel** — no second Render frontend service; `docker-compose` frontend stays local.
- **Frontend lockfile `a` allowlist** — reproducible `npm ci`.
- **Dual-DB `sqlite local` + `postgres prod`** — empty prod assume (local `data/careeros.db` not migrated to prod).

---

## 8. Spec Self-Review Checklist (inline fixes applied now)

- Placeholders: none `TBD/TODO` — all file:linerefs verified `src/*`/`render.yaml`/`Dockerfile`/`frontend/*`.
- Consistency: `workers 1` matches `Dockerfile:63` not `render.yaml:7` old `4`; `buildCommand` no root `npm`; `alembic` handles both engines.
- Scope: single spec `0.1.1 deploy-readiness` (not `0.2` full MVP) — no scope creep via Approach B/C.
- Ambiguity: `checkfirst` semantics clarified per dialect; `Unique` migration handles sqlite `has_table` vs Postgres `ALTER`.

---

## 9. Next: Writing-Plans Handoff

Approved Approach A + 5 sections. After commit, `writing-plans` skill creates slice `feature/JAA-MVP-deploy-readiness` tasks (migrations, render, gitignore, PII, guard) — the only skill after `brainstorming` on Architectural per `superpowers` workflow.
