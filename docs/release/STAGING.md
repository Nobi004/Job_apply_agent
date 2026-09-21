# Staging — REL-014 (topology, parity, deploy/refresh)

Date: 2026-09-15 · Branch: `chore/production-release-gates` (HEAD moves with hardening commits — see `.superpowers/sdd/2026-09-14-production-release-gates/progress.md`)

## 1. Topology statement (binding)

**No separate staging environment exists. The live Compose stack IS the
de-facto staging.** Every staging claim in the ledger was proven against it.
Consequences: destructive operations (`down -v`, stopping postgres/redis,
rebuilding `web`) are forbidden here — they would destroy the very staging
they are meant to test. Fault-injection is via API inputs/test doubles only.

Live staging composition (`docker-compose.yml`, observed 2026-09-15 via
`docker compose ps` + `/health` + `/ready`):

| Service | Image / command | Observed status | Notes |
|---|---|---|---|
| postgres | postgres:16-alpine, volume `postgres-data` | healthy | PG 16 = production major version |
| redis | redis:7-alpine | healthy | rate-limit + cache; `/ready` confirms `redis connected` |
| web | built `Dockerfile` (py3.11-slim, non-root `careeros`, `read_only:true`), `:8000` | healthy (up 11h) | `ENVIRONMENT=production`, Alembic-managed PG, `/health ok` |
| frontend | node20-alpine standalone, `:3000` | healthy | `NEXT_PUBLIC_API_URL=/api`, `BACKEND_URL=http://web:8000` |
| bot | same image, `python -m src.main --bot` | unhealthy (KNOWN, non-gating) | healthcheck probes a port the process doesn't serve; see `COMPOSE_E2E_TRANSCRIPT.md` + `STAGING_E2E_SCRIPT.md`. Do not gate on it |
| scheduler | same image, `python -m src.worker.scheduler` | unhealthy (KNOWN, non-gating) | same healthcheck reason; 5-min ticks succeeding (see `OBSERVABILITY.md` class 2, `SCHEDULER_PROBE.md`) |
| volumes | `postgres-data`, `app-data:/app/data` | present | persistence + backup proven (`PERSISTENCE_MATRIX.md`, `BACKUP_RESTORE.md`) |
| networks | `backend` (internal), `frontend` | present | |

HTTPS: n/a locally (plain `http://localhost:8000` / `:3000`); TLS terminates
at the production edge (Render/hosting), not in this stack.

## 2. Env parity table — staging (Compose) vs production targets

| Concern | Staging (live Compose, observed) | Prod target A: Compose VPS | Prod target B: Render | Gap owner |
|---|---|---|---|---|
| Postgres | 16-alpine, `postgres-data` volume, Alembic `upgrade head` via entrypoint | same topology | managed `job-search-db` starter PG, same Alembic flow | — (code path shared) |
| Redis | redis:7-alpine in-network | same | **no Redis in `render.yaml`** | tech lead — decide: add Redis or accept in-memory fallback (degraded rate limiting) |
| LLM | default `ollama` unless env overrides; fail-fast validator fixed (`9619a7e`), resume parse falls back to local (`parse_source=local` observed) | must set `LLM_PROVIDER=openrouter` + key (fail-fast proven in tests) | same, plus `OPENROUTER_API_KEY sync:false`; Render boot with OpenRouter NOT TESTED here | release captain — redacted boot proof on Render before REL-016 |
| Files | `app-data:/app/data`, writable as `careeros`, in backup (`STORAGE.md` GO) | same | **no disk in `render.yaml` → ephemeral; NO-GO for file features** (`STORAGE.md`) | tech lead — attach disk or scope Render release to non-file features |
| Secrets | repo-root `.env` (never committed, never printed) | host env / vault | Render env vars, secrets `sync:false` | ops — verify none tracked; no `eyJ`/values in transcripts |
| Frontend↔backend URL | `:3000` → `http://web:8000` in-network | prod `CORS_ORIGINS`/`FRONTEND_URL` must be set | same + Render service URLs | release captain — verify at deploy smoke |
| Observability | human logs + `X-Request-ID`, no Sentry, no alerts (`OBSERVABILITY.md`, 3 P1 GAPs) | needs `LOG_JSON=true` + `SENTRY_DSN` + minimal alert | same | backend/ops — GAP-1..3 before burn-in |
| Migrations | real `alembic upgrade head`, single head `59bda3d505e9` | same | same (`alembic upgrade head && uvicorn` in `render.yaml`) | — |
| Scheduler replicas | exactly 1 (multi-instance duplicates proven, `SCHEDULER_PROBE.md`) | exactly 1 | cron `0 9 * * *` + max 1 web-side tick source | ops — enforce replica count |

## 3. Deploy / refresh steps (staging-safe; never destructive)

```sh
# From repo root. NEVER docker compose down -v here (destroys staging data).
STAGING="docker compose -p careeros-staging -f docker-compose.yml -f docker-compose.staging.yml"
$STAGING pull postgres redis                 # only third-party images
$STAGING up -d --build postgres redis        # wait healthy
$STAGING up -d --build web frontend scheduler # bot only if TELEGRAM_BOT_TOKEN set
# (Host ports come from the staging overlay only — web on 127.0.0.1:8001.)
docker compose ps                                  # gate: web + postgres healthy
docker compose exec web alembic current            # expect single head 59bda3d505e9
curl -s localhost:8000/health; curl -s localhost:8000/ready
# Refresh without data loss:
docker compose restart web                         # or: down (NO -v) + up -d, volumes kept
# Pre-change safety: scripts/backup.sh ./backups/pre-<change> (see BACKUP_RESTORE.md)
```

`web` was NOT rebuilt for this task (Task 12 hazard still applies); all
checks above were exec/read-only plus safe API probes. Future rebuilds only
after the Task 12 hazard is cleared (explicit reachable `OLLAMA_BASE_URL` or
`LLM_PROVIDER=openrouter`); until then refresh via restart / down-without-`-v` only.
