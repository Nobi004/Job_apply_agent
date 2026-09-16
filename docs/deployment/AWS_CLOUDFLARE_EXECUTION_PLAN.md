# AWS + Cloudflare Production Execution Plan — Job_apply_agent

> Binding decision (§1): `Frontend → Cloudflare`, `Backend → AWS`, `Files → Cloudflare R2`, `DNS/WAF → Cloudflare`.
> Scope: deployment + operational hardening only. No product features, no broad refactors, no PG/Redis/FastAPI replacement.
> Prerequisite: release baseline on `chore/production-release-gates` (PG-16 CI, single Alembic head, backup/restore scripts) is largely built — this plan executes the AWS/Cloudflare cutover on top of it.
> Current HEAD at plan creation: `chore/production-release-gates @ 4c2dab0`, 29 commits ahead of `develop (c9b3f49)`, single Alembic head `59bda3d505e9`.

---

## 1. Repository State

### 1.1 OBSERVED (verified by read, 2026-09-15)

| Area | Path | State |
|---|---|---|
| Branches | `chore/production-release-gates` (HEAD `4c2dab0`), `develop` (`c9b3f49`), `feature/resume-library` (`4f7e8f0` + atomic-upload fix `cd5c1a9`), `main` (`846cc9c`) | Hardening branch contains resume-library fix + PG CI + backup/restore + persistence/scheduler proofs |
| CI | `.github/workflows/ci.yml` — backend (ruff/format/mypy/bandit/pip-audit/pytest), frontend (eslint/tsc/build), docker (build+smoke), integration SQLite, `postgres-integration` PG-16 service with `alembic upgrade head`, single-head assert, `current==head`, register→OTP-verify→login→resume lifecycle | Meets §4 baseline shape; do not rebuild |
| Deploy | `.github/workflows/deploy.yml` — Render-only (`washraf/render-deploy` on `main`) | Must be replaced per §24; Render kept until AWS proven (§51) |
| Compose | `docker-compose.yml` — `postgres:16-alpine`, `redis:7-alpine`, `web:8000`, `frontend:3000`, `bot`, `scheduler`; `backend` network `internal:true`; `read_only:true`, `no-new-privileges`, `cap_drop:ALL`, log rotation `10m/3`, volumes `postgres-data` + `app-data` | Good MVP base; needs `docker-compose.prod.yml` without frontend |
| Docker | `Dockerfile` (py3.11-slim, non-root `careeros`, `entrypoint.sh` runs migrations, `HEALTHCHECK /health`); `Dockerfile.frontend` / `frontend/Dockerfile` (node20-alpine standalone) | Implemented |
| Frontend | `frontend/package.json` — Next `^14.2.0`, `output:standalone` in `frontend/next.config.js`, rewrite `/api/:path* → BACKEND_URL (http://web:8000)`; `NEXT_PUBLIC_API_URL=/api` | SSR-capable; Cloudflare method must be chosen for Next 14.2, not old Pages tutorial |
| Config | `src/config.py` Settings — fail-fast JWT/SECRET in prod, SQLite warning in prod, OpenRouter-key fail-fast added in `9619a7e`; `.env.example` (77 lines) defaults `LLM_PROVIDER=ollama`, SQLite | Prod must override to `openrouter` + PG explicitly |
| Backup | `scripts/backup.sh` (host orchestrator: `pg_dump --format=custom` from `postgres` container + `tar -czf` of `/app/data` from `web`, SHA256SUMS self-verify), `scripts/restore.sh`, `backups/` | Exists; needs R2 destination + retention automation |
| Release docs | `docs/release/` — 13 files (`BACKUP_RESTORE`, `BRANCH_PROTECTION`, `COMPOSE_E2E_TRANSCRIPT`, `OBSERVABILITY`, `PERSISTENCE_MATRIX`, `PRODUCTION_RELEASE_PLAN`, `RC_PR`, `ROLLBACK`, `SCHEDULER_PROBE`, `STAGING*`, `STORAGE`) | Extend, don't duplicate |
| Storage | `src/api/routes/resumes.py` — `DATA_ROOT=data/resumes`, tmp→flush→promote→commit with compensating cleanup (fix `cd5c1a9`), no `StorageBackend` abstraction, no R2 keys | R2 work is greenfield |
| Scheduler | `src/worker/scheduler.py` (APScheduler AsyncIO 5-min), probe docs exist | Prod invariant `replicas=1` not yet enforced in Compose |
| Secrets | `.env` present locally (never commit), `.gitleaks.toml`, `.secrets.baseline`, `.pre-commit-config.yaml` | Need `docs/security/SECRET_ROTATION.md` |

### 1.2 INFERRED (must prove, not assume)

- Two scheduler replicas likely double-process without lock — probe, don't assume.
- `read_only:true` + `tmpfs /tmp` may break paths writing outside `/app/data`, `/tmp` — clean-test will prove.
- No R2/`boto3` usage yet — grep in build mode to confirm before abstracting.
- Render has no disk/Redis/scheduler/bot — file features lost on redeploy if Render kept for docs.

### 1.3 BLOCKING before infra code

- [ ] Confirm `develop` HEAD `c9b3f49` CI green, then rebase/merge strategy for `chore/production-release-gates` (already 29 ahead — prefer rebase onto latest `develop` only if `develop` moved; otherwise freeze base).
- [ ] Verify P0 baseline: PG CI green, single head, resume lifecycle, backup/restore scripts present.
- [ ] Secret-scan + rotation check (§23) before any prod credential creation.

---

## 2. Branch Reconciliation Plan

Intended sequence (§3):

```text
feature/resume-library (4f7e8f0, atomic fix cd5c1a9) — ALREADY absorbed into chore/production-release-gates
  ↓
develop (c9b3f49)
  ↓
chore/production-release-gates (4c2dab0, +29) — CURRENT WORKING BRANCH
  ↓
PR → develop (release-hardening review, full CI incl. PG)
  ↓
create chore/aws-cloudflare-production from green develop
```

Steps:

1. `git fetch origin && git rev-list --left-right --count develop...chore/production-release-gates` (known: 0/29) and `main...develop` (known: 19/147) — record in PR body.
2. Do NOT rewrite history of `chore/production-release-gates` (already pushed, `origin/chore/production-release-gates` tracks HEAD). If `develop` advanced, `git rebase origin/develop` on the new `chore/aws-cloudflare-production` branch only.
3. Migration compatibility: `alembic heads` must stay single (`59bda3d505e9`) across every merge; check `alembic/versions/` for branches before each PR.
4. No AWS/Cloudflare implementation from outdated branch — all DEP work branches from `chore/aws-cloudflare-production`.

---

## 3. Architecture

```mermaid
flowchart TB
    Internet --> CF[Cloudflare<br/>DNS / TLS / WAF / CDN]
    CF --> APP[app.domain.com<br/>Cloudflare Frontend<br/>Next.js 14.2 standalone]
    CF --> API[api.domain.com<br/>AWS Backend<br/>Docker host]
    API --> WEB[FastAPI web]
    API --> PG[(PostgreSQL 16<br/>private, volume)]
    API --> REDIS[(Redis 7<br/>private, internal net)]
    API --> SCHED[scheduler x1]
    API --> BOT[Telegram bot x1]
    WEB --> PG
    WEB --> R2[(Cloudflare R2<br/>private objects)]
    WEB --> LLM[LLM provider<br/>OpenRouter explicit]
    WEB --> OAUTH[Google OAuth]
    WEB --> TG[Telegram API]
    WEB --> SENTRY[Sentry if configured]
```

- One AWS compute instance for beta: FastAPI + PG + Redis + scheduler + bot in `docker-compose.prod.yml`. No ECS/EKS/RDS/ElastiCache now; design for later migration without app rewrites.
- Frontend NOT on AWS in prod. Backend NOT exposed except 80/443 via reverse proxy, proxied by Cloudflare.
- Files: PG = metadata/ownership/relationships/status/hash/object-key/created_at/content-type; R2 = bytes only.

---

## 4. AWS Design (DEP-005, DEP-006)

- **Compute:** single EC2 (preferred `t3.small`, fallback Lightsail equivalent) — Ubuntu LTS, Docker + Compose plugin. Criteria: low cost + reliability + simple ops + Compose compat. Credits applied if available.
- **Topology (`docker-compose.prod.yml` overriding `docker-compose.yml`):** `web`, `postgres`, `redis`, `scheduler`, `bot` + `frontend` (beta keeps Docker standalone frontend on host; removal gated on Workers migration — see `CLOUDFLARE.md` §1). Keep `internal:true` backend net, `read_only:true`, `no-new-privileges`, `cap_drop:ALL`, log `10m/3`, volumes `postgres-data`, `app-data`. Fix `CORS_ORIGINS` (currently localhost-baked) via env override. `ENVIRONMENT=production`, `DATABASE_URL` → `postgres:5432`, `REDIS_URL` → `redis:6379`.
- **Bootstrap (`scripts/bootstrap_aws_host.sh`):** Docker/Compose, deploy user (non-root, docker group), dirs `/opt/careeros`, logrotate, UFW prereqs, unattended-upgrades, chrony. Idempotent, re-runnable, no secrets.
- **Hardening:** auto security updates, minimal ports, key-only SSH (or SSM only), password login off, Docker socket restricted, log rotation, disk monitoring, NTP. Document in `docs/deployment/AWS.md`.
- **Scheduler invariant:** `deploy.replicas: 1` equivalent (Compose `scale=1` + documented `COMPOSE_PROFILES` guard + CI check rejecting `replicas > 1`). No distributed lock build now.

---

## 5. Cloudflare Frontend Design (DEP-004)

- **Next 14.2 verdict (verified 2026-09-15):** Workers BLOCKED — adapter 1.x requires Next ≥15.5, and the Next-14-compatible 0.6.x line ships CVE-2025-6087 (SSRF, CVSS 9.1). Beta uses Docker standalone behind Cloudflare proxy; Workers follow-up gated on Next 15 upgrade. Detail in `docs/deployment/CLOUDFLARE.md`.
- **Hostnames:** `domain.com → frontend`, `www → redirect to apex`, `api → AWS origin`. Alt `app.domain.com` alias if apex reserved for marketing — decide at DNS step, support both via redirect.
- **API wiring:** prefer `app.domain.com/api/* → rewrite/proxy → https://api.domain.com/*` if Cloudflare target supports rewrites reliably; else `NEXT_PUBLIC_API_URL=https://api.domain.com` + strict CORS. Choose one, document why. Never `http://localhost:8000` in prod.
- **Environments:** `development / preview / production` with separate env sets. Audit every `NEXT_PUBLIC_*` — public by definition. Never expose JWT/LLM/Google-secret/Telegram/R2/AWS/DB via `NEXT_PUBLIC_*`.
- **CD:** frontend deploys independent of backend: `frontend change → frontend CI (eslint/tsc/build) → Cloudflare preview → merge → production`. Backend changes don't redeploy frontend unless API compat requires.

---

## 6. R2 Design (DEP-007, DEP-008)

- **Abstraction (`src/storage/` or `src/resume/storage.py` — confirm path in build):**
  ```python
  class StorageBackend:
      def put(...) -> str: ...
      def get(...) -> bytes: ...
      def delete(...) -> None: ...
      def exists(...) -> bool: ...
      def generate_download_url(...) -> str: ...
  ```
  `LocalStorageBackend` (dev/tests, under `/app/data`) + `R2StorageBackend` (prod, S3-compatible via `boto3`/`aioboto3` against `R2_ENDPOINT`). No direct R2 calls in routes — centralize.
- **Keys:** `users/{user_id}/resumes/{uuid}`, `users/{user_id}/applications/{application_id}/resume/{uuid}`, `users/{user_id}/applications/{application_id}/cover-letter/{uuid}`. Original filename/metadata in PG. Ownership check on every read/delete.
- **Security:** private by default, backend-only creds, short-lived signed download URLs, content-type + max-size validation, preserve flush-promote-commit consistency from `cd5c1a9`.
- **Migration (`scripts/migrate_local_storage_to_r2.py`):** DB record → verify local → upload → verify (HEAD/ETag) → update metadata → optionally delete local only after verify. Idempotent, restart-safe. If no prod data, document "migration unnecessary" with evidence (`ls data/`, DB count).

---

## 7. Network / Security Design

- **AWS SG:** inbound public `80/443` only. No `5432/6379/8000` public. SSH restricted to operator IPs or SSM-only (preferred: SSM, no open 22).
- **Proxy:** Caddy (preferred for auto-TLS + simple Caddyfile) fronting `web:8000`, or Nginx if operator prefers. Cloudflare `Full (strict)` TLS to origin. Document choice in `AWS.md`.
- **Cloudflare:** HTTPS redirect, TLS 1.2+, managed WAF rules, bot baseline, request-size limits, rate limits on `/auth/login`, `/auth/register`, `/auth/reset`, upload, LLM-generate endpoints. App-level limits (slowapi/Redis) remain — Cloudflare is not sole defense.
- **CORS:** explicit `https://domain.com, https://www.domain.com, https://app.domain.com` only. No `*` for authed APIs. OAuth redirect URIs must exactly match prod.
- **Auth audit:** bearer/refresh/cookies (`Secure`, `HttpOnly`, `SameSite=Lax/None` per cross-subdomain need, domain scope), HTTPS-only, CORS credentials tested on real `app.`+`api.` topology.
- **Health:** `/livez` (process alive) + `/readyz` (PG+Redis+R2-reachability light checks). No secrets in payloads.

---

## 8. Secrets Model (DEP-010 + §23)

- **Store:** SSM Parameter Store (`SecureString`) preferred if AWS perms allow; fallback host `/etc/careeros/.env.prod` mode `0600` owned by deploy user, never committed, excluded from plaintext backups. Document choice + rotation (`aws ssm put-parameter --overwrite` or edit+restart procedure).
- **Matrix:** `ENVIRONMENT, DATABASE_URL, POSTGRES_PASSWORD, REDIS_URL, JWT_SECRET_KEY, SECRET_KEY, LLM_PROVIDER=openrouter, LLM_MODEL, OPENROUTER_API_KEY, LLM_API_KEY, R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME, R2_ENDPOINT, GOOGLE_CLIENT_ID/SECRET/REDIRECT_URI, TELEGRAM_BOT_TOKEN/USERNAME, FRONTEND_URL, CORS_ORIGINS, SENTRY_DSN`. Use exact `src/config.py` aliases; no duplicates.
- **Validation:** prod fails fast on missing JWT/SECRET/DATABASE_URL/OpenRouter key; prod refuses SQLite and unreachable `ollama` default. No secret echo in logs.
- **History:** run `gitleaks detect --source .`, verify `.pre-commit-config.yaml` hook, rotate any previously exposed token, record in `docs/security/SECRET_ROTATION.md` (procedure only, zero secret values).

---

## 9. CI/CD Model (DEP-011, DEP-012 + §25, §26, §49, §50)

```text
main merge → required CI (backend+frontend+docker+PG-integration) → build/version (image tag = SHA)
  → backup → fetch release → alembic upgrade head (single runner) → verify current==head
  → restart web/scheduler/bot → health (/livez//readyz) → smoke → notify → GO ledger update
```

- **AWS mechanism:** SSM Run Command (preferred — no long-lived SSH keys) else GH Actions + SSH with restricted key. Evaluate SSM vs SSH vs CodeDeploy in `AWS.md`, pick smallest reliable.
- **Safety:** pre-checks (disk, head match, secrets present) → migrate → deploy → verify → auto-rollback trigger on health/smoke fail. Short controlled restart acceptable for MVP if documented.
- **Frontend CD** separate (see §5). API compat rule: additive-only or coordinated deploy; document.
- **Gates:** `develop` + `main` protected (PR-only, required CI incl. PG, no force/delete/direct push). GH Environments `staging` + `production`; prod requires release-gate green. If plan limits block rulesets, document closest enforceable + UI steps (existing `docs/release/BRANCH_PROTECTION.md` as base).

---

## 10. Backup / Restore Model (DEP-013, DEP-014)

- **PG:** nightly `pg_dump --format=custom` via `scripts/backup.sh` → gzip+age-encrypt → upload to R2 backup bucket (separate from file bucket) — never host-local only. Retention `daily 7 / weekly 4 / monthly optional`; prune script to avoid accumulation.
- **R2 files:** versioned bucket / cross-bucket copy for backup class; host `files.tgz` becomes legacy once R2 live.
- **Drill:** `docs/release/DISASTER_RECOVERY.md` — known data → backup → destroy → fresh env → restore DB (`pg_restore`) + files → `alembic upgrade head` → boot → verify user/resume-metadata/R2 objects/app. Backup invalid until restore PASS.

---

## 11. Staging Model (DEP-017)

- `staging frontend → Cloudflare preview`, `staging API → separate AWS host or separate Compose project on same host with isolated ports`, `staging files → separate R2 bucket/prefix`, `staging DB → separate database`, separate creds. Never mix staging/prod data.
- Staging uses PG + Redis + prod-style secrets + OpenRouter + real migrations + HTTPS.

---

## 12. Production Cutover Model (DEP-019)

```text
backend healthy (direct/internal) → frontend healthy → R2 verified → DB verified
  → Cloudflare DNS created → TLS active → api hostname tested → app hostname tested
  → auth tested → critical smoke → GO verdict
```

No DNS switch until staging lifecycle PASS. Rollback instructions prepared before DNS change.

---

## 13. Rollback Model

- **App:** previous Docker image / release SHA (`docker compose pull <prev> && up -d` or SSM equivalent). Keep last 3 images tagged.
- **DB:** forward-compatible migrations preferred; no auto `alembic downgrade` in prod. Destructive migration requires verified backup + explicit approval + downgrade test in staging first.
- **Frontend:** Cloudflare instant rollback to previous deployment.
- Procedure lives in `PRODUCTION_RUNBOOK.md` + `docs/release/ROLLBACK.md` (extend).

---

## 14. Task Backlog

For every task: Goal / Reason / Current state / Exact files / Steps / Tests / Failure cases / Security / Dependencies / Exit criteria / Priority / Complexity / Evidence. No time estimates.

| ID | Goal | Files | Priority | Complexity |
|---|---|---|---|---|
| DEP-001 Baseline reconciliation | Clean base for infra work | git history, `docs/release/*` | P0 | S |
| DEP-002 Architecture doc | Binding infra decision | `docs/architecture/PRODUCTION_INFRASTRUCTURE.md` | P0 | M |
| DEP-003 Branch protection | No accidental releases | GitHub rulesets, `docs/release/BRANCH_PROTECTION.md` | P0 | XS |
| DEP-004 Cloudflare frontend | `app.domain` live, no localhost | `frontend/`, `docs/deployment/CLOUDFLARE.md` | P0 | M |
| DEP-005 AWS bootstrap | Safe host | `scripts/bootstrap_aws_host.sh`, `docs/deployment/AWS.md` | P0 | M |
| DEP-006 Production Compose | Prod topology, scheduler=1 | `docker-compose.prod.yml` | P0 | S |
| DEP-007 R2 abstraction | Private file store | `src/storage/*`, `src/api/routes/resumes.py`, `docs/deployment/R2.md` | P0 | M |
| DEP-008 R2 migration | Safe local→R2 move | `scripts/migrate_local_storage_to_r2.py` | P1 | S |
| DEP-009 Production config | Explicit, fail-fast | `src/config.py`, `.env.example`, compose env | P0 | S |
| DEP-010 Secrets | No committed secrets, rotation | SSM/host env, `docs/security/SECRET_ROTATION.md` | P0 | S |
| DEP-011 AWS CI/CD | Deterministic backend deploys | `.github/workflows/deploy-aws.yml` (new), retire Render path | P0 | M |
| DEP-012 Frontend CI/CD | Independent frontend flow | Cloudflare config, frontend workflow | P1 | S |
| DEP-013 Backup | Automated PG→R2 | `scripts/backup.sh`, cron/systemd timer | P0 | S |
| DEP-014 Restore drill | Proven recovery | `docs/release/DISASTER_RECOVERY.md` | P0 | M |
| DEP-015 Observability | Diagnosable prod | `src/logging_config.py`, `src/monitoring/`, health routes | P1 | S |
| DEP-016 DNS/WAF | Secure edge | Cloudflare dashboard-as-code doc + tests | P0 | S |
| DEP-017 Staging | Prod-like pre-prod | staging compose/env/R2/DB | P0 | M |
| DEP-018 Staging E2E | Full lifecycle proof | `docs/release/STAGING_E2E_SCRIPT.md` results | P0 | M |
| DEP-019 Cutover | Ordered DNS switch | runbook checklist | P0 | S |
| DEP-020 Post-deploy verification | Smoke + verdict | `docs/release/PRODUCTION_GO_LIVE.md` | P0 | S |

---

## 15. Dependency Graph

```text
DEP-001 Release baseline
        │
        ▼
DEP-002 Architecture
        │
        ├─────────────┐
        ▼             ▼
DEP-005 AWS       DEP-004 Cloudflare frontend
        │             │
        ▼             │
DEP-006 Compose       │
        │             │
        ├──────┐      │
        ▼      ▼      │
DEP-007 R2  DEP-009 Config
        │      │
        └──┬───┘
           ▼
       DEP-010 Secrets
           │
           ├───────────────┐
           ▼               ▼
      DEP-011 AWS CD   DEP-012 frontend CD
           │               │
           └───────┬───────┘
                   ▼
            DEP-013 Backup
                   │
                   ▼
            DEP-014 Restore
                   │
                   ▼
            DEP-015 Observability
                   │
                   ▼
            DEP-016 DNS/WAF
                   │
                   ▼
              DEP-017 Staging
                   │
                   ▼
              DEP-018 E2E
                   │
                   ▼
        DEP-003 Branch protection
                   │
                   ▼
        DEP-019 Production cutover
                   │
                   ▼
        DEP-020 Post-deploy verification
```

Parallelizable: DEP-004 ∥ DEP-005; DEP-007 ∥ DEP-009; DEP-011 ∥ DEP-012.

---

## 16. Release Gates

Tracked in `docs/release/PRODUCTION_GO_LIVE.md` — states `PASS / FAIL / PARTIAL / NOT TESTED`, no PASS without evidence (log/URL/SHA).

| Gate | Evidence |
|---|---|
| App CI + PG CI + migrations | Actions URLs, `alembic current==head` |
| Frontend deployment | Cloudflare preview + prod URLs |
| Backend deployment | SSM/Actions logs, health checks |
| R2 / DNS / TLS / CORS / OAuth / LLM / scheduler / Telegram | Config dumps (redacted) + functional probes |
| Backup / restore / observability / security / branch protection / staging / smoke / rollback | Scripts + drill transcripts + dashboards + ruleset JSON |

---

## 17. Risk Register

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| Single-host failure (PG+Redis+app same box) | Beta outage/data risk | Automated R2 backups + proven restore + documented RDS path; accept for beta | Platform |
| Scheduler duplication | Double jobs/notifications | `replicas=1` invariant + CI guard; lock only if probe proves dup | Backend |
| R2 auth/ownership bug | Cross-user file leak | Private default + ownership checks + signed URLs + negative tests | Backend |
| OAuth/CORS cross-subdomain break | Login dead in prod | Real-domain staging test, exact redirect URIs | Full-stack |
| Disk exhaustion (docs+DB+logs) | Outage | Log caps, disk alerts, runbook `df`/`docker system df` checks | Platform |
| LLM cost overrun | Bill shock | Per-user quotas, daily budget `LLM_DAILY_BUDGET`, usage tracking | Backend |
| Secret leak in history | Account takeover | Gitleaks scan + rotation + pre-commit enforcement | Security |
| Render↔AWS drift during transition | Split-brain deploys | Deprecate Render workflow immediately after first green AWS deploy | Release |

---

## 18. Cost-Control Considerations

- **AWS:** Budget + billing alert (e.g. $20 actual + $40 forecast), `t3.small` single box, gp3 30GB, no NAT/LB for beta. Credits tracked.
- **Cloudflare:** R2 storage + Class A/B ops + Workers requests monitored; lifecycle rule to `Standard-IA` equivalent for old backups; frontend usage alerts.
- **LLM:** `LLM_DAILY_BUDGET`, per-user quotas, provider usage dashboard; OpenRouter key scoped; cache enabled (`LLM_CACHE_ENABLED=true`).
- Document expected monthly cost centers in `PRODUCTION_GO_LIVE.md` before cutover.

---

## 19. GO / NO-GO Framework

- **GO:** all P0 PASS, staging lifecycle PASS, rollback + backup/restore proven, P1s fixed or explicitly accepted with owner+mitigation.
- **CONDITIONAL GO:** no P0 open; only documented P1 risks remain with mitigation + expiry review date.
- **NO-GO:** any P0 open, PG CI red, migration fail, R2 auth/ownership bug, backup/restore unproven, staging critical fail, missing prod secrets, broken OAuth/auth, scheduler ≠1, DB/Redis public, branch protection absent without exception.

Final report shape (§60):

```text
Production architecture:
Frontend: Cloudflare
Backend: AWS
Database: PostgreSQL
Cache: Redis
Files: Cloudflare R2
DNS/WAF: Cloudflare
LLM: openrouter
Scheduler replicas: 1
Deployment: GitHub Actions → AWS / Cloudflare

Release confidence: XX/100
P0 blockers: ...
P1 risks: ...
Staging: PASS / FAIL
Backup: PASS / FAIL
Restore: PASS / FAIL
Production readiness: GO / CONDITIONAL GO / NO-GO
Recommended next action: ...
```

---

## Appendix: Implementation Rules (binding)

1. Small commits, one concern each. 2. Never commit secrets. 3. Never weaken tests to pass CI. 4. No broad `try/except` hiding failures. 5. No disabling security gates. 6. Never bypass Alembic / hand-edit prod schema. 7. Never expose PG/Redis publicly. 8. Never public R2 for convenience. 9. Never prod data in staging. 10. Never direct-deploy unreviewed branch. 11. Never >1 scheduler. 12. No destructive migration without verified backup. 13. Prefer reversible + explicit. 14. Preserve dev + testability. 15. Evidence for every claim.
