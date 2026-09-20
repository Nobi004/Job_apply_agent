# Production Infrastructure — AWS + Cloudflare (DEP-002)

> Binding decision: Frontend → Cloudflare, Backend → AWS, Files → Cloudflare R2, DNS/WAF → Cloudflare.
> Beta topology: single AWS compute host running Docker Compose prod stack. No ECS/EKS/RDS/ElastiCache for beta.
> Repo refs: `docker-compose.yml` (postgres:16-alpine, redis:7-alpine, web, bot, scheduler), `Dockerfile`, `frontend/Dockerfile` (Next 14.2 standalone), `src/config.py`, `src/api/routes/health.py` (`/health`, `/ready`), `scripts/backup.sh` / `restore.sh`.

## Components

### Cloudflare

- **DNS:** apex `domain.com → frontend`, `www → redirect to apex`, `api → AWS origin`. Proxied (orange cloud) so origin IP is hidden. Exact records in `docs/deployment/CLOUDFLARE.md`.
- **TLS:** `Full (strict)` to origin; min TLS 1.2; HSTS + HTTPS redirect at edge.
- **WAF/security:** managed ruleset, bot baseline, request-size limits, rate limits on `/auth/login`, `/auth/register`, `/auth/reset`, resume upload, LLM-generate endpoints. Cloudflare is outer layer only — app-level limits stay.
- **Frontend hosting (beta):** Docker `standalone` image on the AWS host, behind Cloudflare proxy. Workers + OpenNext deferred: adapter 1.x needs Next ≥15 (repo is 14.2) and the Next-14-compatible 0.6.x line ships CVE-2025-6087 (SSRF, CVSS 9.1). Follow-up after Next 15 upgrade. Pages static-export NOT suitable (`output:standalone` + `BACKEND_URL` rewrites).
- **R2:** two buckets — `careeros-files-prod` (private user docs) + `careeros-backups-prod` (PG dumps). Private by default, signed-URL reads. Detail in `docs/deployment/R2.md`.
- **Caching:** cache `/_next/static/*` + `public/*` aggressively; `Bypass` for `/api/*` and authed HTML. No caching of signed R2 URLs.

### AWS

- **Compute:** one EC2 (`t3.small` preferred, `t3.micro` minimum) Ubuntu 22.04 LTS, Docker + Compose plugin. Lightsail equivalent acceptable if credits/ops prefer it. Rationale: lowest cost that fits current Compose app without rewrite; 2 vCPU / 2 GB handles FastAPI + PG + Redis + scheduler + bot for controlled beta.
- **Network/firewall:** SG inbound `80/443` from `0.0.0.0/0` (via Cloudflare, optionally restricted to CF IP ranges), `22` closed (SSM-only admin) or restricted to operator IPs. No `5432/6379/8000` ingress. Outbound `443` for OpenRouter/Google/Telegram/R2 + `80` for package updates.
- **Docker runtime:** `docker-compose.yml` + `docker-compose.prod.yml` (prod overlay: removes `frontend`, overrides env/CORS, pins images by SHA). `entrypoint.sh` runs `alembic upgrade head` — in prod only ONE container may migrate (see deployment model).
- **PostgreSQL 16:** container `postgres:16-alpine`, volume `postgres-data:/var/lib/postgresql/data`, `restart: unless-stopped`, private to `backend` internal network. Strong `POSTGRES_PASSWORD` via SSM/host env. Nightly `pg_dump --format=custom` → R2 backups bucket. Migration path to RDS documented (same PG 16, connection-string swap, no code change) — not built now.
- **Redis 7:** container `redis:7-alpine`, internal network only, used for rate-limit + cache (`src/cache/redis_cache.py`, `REDIS_URL`). Loss of cache/ratelimit state is acceptable (rebuilt); no irreplaceable domain state may live only in Redis. Persistence: AOF on, snapshot volume optional.
- **Scheduler:** `python -m src.worker.scheduler` (APScheduler AsyncIO, `SCHEDULER_INTERVAL_MINUTES=5`, overlap-guarded `_tick_running`). **Invariant: exactly 1 replica.** Compose must never scale it; CI guard rejects `replicas > 1`. No distributed lock for beta.
- **Telegram:** `python -m src.main --bot` polling, exactly 1 replica (same invariant as scheduler). Webhook model deferred — polling avoids public callback surface.
- **OS storage:** `/opt/careeros` checkout + Docker volumes only. App writes only to `/app/data` (mounted `app-data`) and `/tmp`. `read_only:true` + `tmpfs /tmp` enforced per existing compose hardening.
- **System startup:** systemd unit `careeros-compose.service` (`Requires=docker.service`, `ExecStart=docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d`, `ExecStop=... down`) + `Restart=always`. Survives reboot.
- **Logging:** json-file `10m/3` rotation (already in compose) + `src/logging_config.py` (JSON in prod, `LOG_JSON=true`) + journald/systemd. `docker compose logs` + `/var/log/syslog` are primary; Sentry if `SENTRY_DSN` set.

### External providers

| Provider | Use | Prod config |
|---|---|---|
| LLM | Resume/cover-letter generation, ATS assist | `LLM_PROVIDER=openrouter`, `OPENROUTER_API_KEY` (or `LLM_API_KEY`) required; `src/config.py` fails fast if missing; `ollama` localhost default REJECTED in prod |
| Google OAuth | Login | `GOOGLE_CLIENT_ID/SECRET`, `GOOGLE_REDIRECT_URI=https://app.domain.com/auth/google/callback` (exact match, no localhost) |
| Telegram | Alerts + bot | `TELEGRAM_BOT_TOKEN/USERNAME`, single poller |
| Sentry | Error tracking | `SENTRY_DSN` optional but recommended; `src/monitoring/sentry_setup.py` |

## Architecture diagram

```mermaid
flowchart TB
    U[Browser] --> CF[Cloudflare<br/>DNS / TLS / WAF / CDN]
    CF --> FE[app.domain.com<br/>Docker standalone (beta)<br/>Next.js 14.2 → Workers after Next 15]
    CF --> AP[api.domain.com<br/>Caddy :443<br/>AWS EC2]
    AP --> WEB[FastAPI web :8000<br/>uvicorn x1]
    WEB --> PG[(PostgreSQL 16<br/>postgres-data)]
    WEB --> RD[(Redis 7<br/>internal)]
    WEB --> R2[(R2 files-prod<br/>private)]
    WEB --> LLM[OpenRouter]
    WEB --> GO[Google OAuth]
    WEB --> TG[Telegram API]
    SCH[scheduler x1] --> PG
    SCH --> RD
    BOT[telegram bot x1<br/>polling] --> PG
    PG --> BKP[(R2 backups-prod<br/>pg_dump nightly)]
    FE -.->|/api rewrite or direct| AP
```

## Data flow (request path)

1. Browser → Cloudflare edge (WAF/rate-limit/TLS) → `app.domain.com` (Workers) or `api.domain.com` (origin).
2. Frontend SSR calls backend via `/api/*` rewrite (same origin) or `NEXT_PUBLIC_API_URL=https://api.domain.com` (cross-subdomain + CORS allowlist). Decision recorded in `CLOUDFLARE.md`; one mechanism only.
3. Caddy on EC2 terminates TLS (Cloudflare strict) → `web:8000` (non-root `careeros`, `read_only:true`).
4. FastAPI: auth (`src/auth/`, `src/api/deps.py require_verified`) → PG metadata → R2 bytes via `StorageBackend` (signed URLs for download) → LLM via OpenRouter → Telegram notify.
5. `/health` = liveness (DB check, `src/api/routes/health.py:21`), `/ready` = readiness (DB + Redis). Caddy/Compose healthchecks + deploy gate use them.

## Error handling

- Fail fast at boot on missing prod secrets (JWT/SECRET/DATABASE_URL/OpenRouter/R2) — `src/config.py` validators.
- Migration runs once (single migrator container); concurrent migrators forbidden (entrypoint race documented in `AWS.md` + deploy workflow).
- File/DB consistency: flush → promote tmp→final → commit; compensating cleanup on either failure (existing `cd5c1a9` pattern extended to R2: delete uploaded object if DB commit fails).
- Scheduler overlap guard (`_tick_running`) + per-user commit/rollback; duplicate-run safe by idempotency keys where domain requires (search_runs dedup).

## Testing

- CI gates stay: ruff/format/mypy/bandit/pip-audit/pytest + PG-16 integration (`alembic upgrade head`, single-head assert, register→verify→login→resume lifecycle).
- Clean Compose E2E (`down -v` → up → `ps`/`logs`/`alembic current`/health → restart persistence) before any staging claim.
- Staging lifecycle covers register→upload→parse→ATS→job→application→doc-gen→scheduler→Telegram→restart→backup→restore.

## Later migration (no rewrite)

- PG → RDS: change `DATABASE_URL`, keep SQLAlchemy + Alembic untouched; point backups at RDS snapshots + R2.
- Redis → ElastiCache: change `REDIS_URL`.
- Single host → ECS/EC2 ASG: split `docker-compose.prod.yml` services into task definitions; scheduler/bot stay singleton via ECS `desiredCount=1` + deployment circuit breaker.
