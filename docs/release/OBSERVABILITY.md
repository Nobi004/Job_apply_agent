# Observability proof — REL-013 (diagnosable, not elaborate)

Date: 2026-09-15 · Branch: `chore/production-release-gates` (HEAD moves with hardening commits — see `.superpowers/sdd/2026-09-14-production-release-gates/progress.md`)
Scope: live Compose stack (= de-facto staging, see `STAGING.md`).
Method: fault-injection **via API inputs only** — never stopped postgres/redis,
never `down`, never rebuilt `web`. No new platform, no alert infra built
(per plan constraints).

## Baseline: what observability exists TODAY

| Layer | Implementation | Live state (proven 2026-09-15) |
|---|---|---|
| Request logs | `src/api/middleware/logging.py` — every non-excluded request logs `Request completed` at INFO (2xx/3xx) / WARNING (4xx) / ERROR (5xx), with `request_id`; response carries `X-Request-ID` + `X-Response-Time` | PROVEN — see probes below |
| Log format | `src/logging_config.py` — `JSONFormatter` (timestamp, level, logger, message, request_id, user_id, method, path, client_ip, exception block) if `LOG_JSON=true`, else `HumanFormatter` (`[reqid] [LEVEL] logger: msg`); RotatingFile 10MB×5 only if `LOG_FILE` set | **Human-readable in staging** — `LOG_JSON` unset in `web` container (proven via `docker compose exec web printenv LOG_JSON` → empty); live lines look like `[ab366deb] [WARNING] careeros.api.requests: Request completed`. JSON fields (`user_id`, exception traceback) NOT in staging output today — GAP-2 below |
| Uvicorn access log | container stdout (`INFO: 172.19.0.1:xxxxx - "GET /path HTTP/1.1" 401 ...`) | PROVEN — interleaved with app logs in `docker compose logs web` |
| Sentry | `src/api/main.py:160-167` → `src/monitoring/sentry_setup.py:init_sentry`; `capture_exception` helper; `sentry_sdk.set_user` in `src/api/deps.py:117,153` | **ABSENT** — `SENTRY_DSN` empty in `web` container (proven via exec test `[ -z "$SENTRY_DSN" ]` → `SENTRY_DSN_ABSENT`). No Sentry issue exists for any class below — manual-log runbook applies (§9) |
| Metrics | `src/monitoring/metrics.py` `MetricsCollector` (in-memory counters/gauges/histograms; e.g. `search.runs.started`, `search.jobs.discovered` in `src/search/service.py:42,84`); `GET /metrics` returns event-bus counts (auth required, `src/api/main.py:215-229`) | CODE-ONLY — no Prometheus export, no scrape target, no dashboard; counters reset on restart. GAP-3 below |
| Health | `GET /health` (liveness + DB, `src/api/routes/health.py:21-36`), `GET /ready` (DB + Redis, `:39-64`), `GET /version`; Compose healthchecks on all 6 services | PROVEN — `/health` → 200 `{"status":"ok","database":"connected",...}`; `/ready` → 200 `{"status":"ready",...redis connected}` (2026-09-15) |

## Live probes run for this doc (safe inputs, all redacted)

| Probe | Observed status | Observable artifact (verbatim shape, ids redacted) |
|---|---|---|
| `GET /resumes` unauthenticated | 401 | `[ab366deb] [WARNING] careeros.api.requests: Request completed` + `INFO: ... "GET /resumes HTTP/1.1" 401 Unauthorized` |
| `POST /auth/login` (unknown user) | 422 | `[a6967136] [WARNING] careeros.api.requests: Request completed` + `... "POST /auth/login HTTP/1.1" 422 Unprocessable Entity` |
| `GET /nonexistent-route-xyz` | 404 | `[ebc31402] [WARNING] careeros.api.requests: Request completed` + `... 404 Not Found` |
| `POST /auth/register` malformed body | 422 | uvicorn `... "POST /auth/register HTTP/1.1" 422 Unprocessable Entity` |
| `GET /health`, `GET /ready`, `GET /version` | 200 | bodies as in Baseline table |
| `docker compose logs scheduler --tail` | n/a | 5-min `_tick` successes + `WARNING: Run time of job ... was missed by ...` lines (ticks healthy, see class 2) |

Where to look: `docker compose logs web --tail=N` (app + access logs),
`docker compose logs scheduler --tail=N` (ticks), `curl -s localhost:8000/health|/ready`.

## Per-class verdicts (8/8 covered, 4 live-proven + 4 code-verified, 0 claimed without artifact)

### 1. API 5xx — CODE-VERIFIED, no live sample (GAP-1)
- Path: `RequestLoggingMiddleware` logs `Request completed` at ERROR for status ≥ 500
  (`src/api/middleware/logging.py:91-92`); unhandled raise also hits
  `logger.exception("Request failed: ...")` (`:57-62`).
- No 5xx was triggered live: validation correctly returns 4xx for all bad
  inputs above, and forcing a real 500 would need a code fault or dep outage
  (both out of scope on the live stack). Sentry: ABSENT.
- **Verdict: GAP-1 (P1)** — path exists, live 5xx sample missing.
  Follow-up: capture the first real 5xx (or a staging-only raising probe
  endpoint behind auth, removed afterwards) + set `SENTRY_DSN`.

### 2. Scheduler exception — CODE-VERIFIED + live healthy baseline (GAP-1 scope)
- Path: per-user `logger.exception("Search failed for user %d...")`
  (`src/worker/scheduler.py:71`, also `src/scheduler/personalized_scheduler.py:50`
  and `src/search/service.py:156`); tick-level `logger.exception("Scheduler tick failed...")`
  (`src/worker/scheduler.py:75`); overlap skip logs a WARNING (`:35`).
- Live: ticks succeeding every 5 min with missed-run WARNINGs visible
  (log tail 2026-09-14→15); no exception was injected (would require
  scheduler-input fault, unsafe on live). `metrics.increment("search.runs.started")`
  fires per run but is in-memory only.
- **Verdict: code path verified; live exception sample missing** (covered by GAP-1 follow-up).

### 3. Unhandled exception — CODE-VERIFIED, no live sample (GAP-1 scope)
- Path: `@app.exception_handler(Exception)` → `logger.exception("Unhandled exception: %s %s")`
  + `500 {"detail": "Internal server error"}` (`src/api/main.py:196-203`) — never exposes internals.
- No live 500 triggered (same reason as class 1).
- **Verdict: code path verified; live sample missing** (covered by GAP-1 follow-up).

### 4. LLM call fail — PROVEN (degrades loudly, never raises)
- Path: `_parse_best_effort` swallows LLM errors → local parser
  (`src/api/routes/resumes.py:94-102`); `logger.warning("LLM resume parsing failed, using fallback: %s")`
  (`src/resume/parser.py:99`); same warning shape across `src/ai/features/*`
  (`resume_optimizer`, `ats_scanner`, `cover_letter`, `jd_parser`, …);
  `src/ai/orchestrator.py:34` warns on client creation failure.
- Live artifact: persistence-probe resume id=2 carries `parse_source=local`
  (`PERSISTENCE_MATRIX.md`) — the fallback path exercised against the live stack.
- Where to look: `docker compose logs web | grep -i "using fallback"` + resume row `parse_source`.
- **Verdict: PROVEN.**

### 5. Doc-gen fail — CODE-VERIFIED, no live failure sample
- Path: `logger.exception("Resume generation failed for application %d")`
  and `logger.exception("Cover letter generation failed for application %d")`
  (`src/api/routes/applications.py:470,562`); rendering fallbacks warn in
  `src/intelligence/package_assembler.py:79,134`.
- No live doc-gen failure triggered (needs an authenticated user + application
  mutation beyond this task's probe budget; the failure branch is an exception
  log + 500 via the global handler, same sink as class 3).
- **Verdict: code path verified; live failure sample missing** (covered by GAP-1 follow-up).

### 6. DB fail — CODE-VERIFIED + live healthy baseline (fault injection FORBIDDEN on live)
- Path: `check_db_health` → `logger.error("Database health check failed: %s")`
  (`src/db.py:151`); `/health` returns `{"status":"degraded","database":"error: ..."}`
  (`src/api/routes/health.py:28-31`); `/ready` returns `not_ready`
  (`health.py:57-64`).
- Stopping/killing postgres to force this was explicitly FORBIDDEN on the live
  stack, so only the healthy baseline is live-proven (`/health ok`,
  `/ready ready`, 2026-09-15). Degraded-body shape is code-verified.
- **Verdict: healthy baseline PROVEN; degraded sample code-verified only** (no follow-up possible without a chaos env — noted as accepted limitation, owner: tech lead).

### 7. Auth/security event — PROVEN live
- Live: 401 (`GET /resumes` no token), 422 (bad login/register bodies), 404 —
  each emits `[request_id] [WARNING] careeros.api.requests: Request completed`
  + uvicorn access line (probe table above). Login rate-limiting degrades to
  in-memory with a warning if Redis is down (`src/api/main.py:89`,
  `src/api/middleware/rate_limiter.py:43,57`); Google/OAuth failures warn
  (`src/api/routes/auth.py:478,483`).
- Where to look: `docker compose logs web | grep "WARNING.*Request completed"`;
  correlate via `X-Request-ID` response header.
- **Verdict: PROVEN.**

### 8. Health degradation — PROVEN live (detection yes, alerting no — GAP-3)
- Live: `/health` + `/ready` green observed; Compose `ps` shows
  `web (healthy)`, `postgres (healthy)`, `redis (healthy)`, `frontend (healthy)`,
  `bot`/`scheduler` `unhealthy` — known non-gating status per `STAGING_E2E_SCRIPT.md`
  (healthcheck probes a port the process doesn't serve; not a runtime failure —
  ticks succeed, see class 2).
- Degraded shapes (`degraded`/`not_ready`) are code-verified (class 6).
  No error-rate/5xx/scheduler-fail alert exists anywhere (no alert infra built,
  per constraints).
- **Verdict: detection PROVEN; alerting GAP-3 (P1)** — follow-up: Sentry alert
  or log-based check on 5xx-rate + scheduler-fail once Sentry DSN is set; until
  then §9 manual watch is the runbook.

## GAP register (P1 follow-ups — nothing hidden, nothing claimed)

| ID | GAP | Impact | Follow-up + owner |
|---|---|---|---|
| GAP-1 | No live 5xx/unhandled/scheduler-exception/doc-gen-failure sample; Sentry ABSENT so nothing would page | Real 500s leave only container logs | Set `SENTRY_DSN`, capture first real 5xx (or throwaway raising probe), verify Sentry issue shows `request_id` — owner: backend |
| GAP-2 | Staging logs are human-readable, not JSON (`LOG_JSON` unset) — no `user_id`/exception-traceback fields in output | Slower correlation | Set `LOG_JSON=true` (+ `LOG_FILE` if file retention wanted) for prod/staging — owner: backend/ops (one-line env change) |
| GAP-3 | No metric export, no alert (error-rate, 5xx, scheduler-fail) | Silent degradation possible | Minimal Sentry/log-based alert post-GAP-1; until then §9 manual watch — owner: ops |

## 9. Manual-log runbook (applies TODAY, no Sentry)

```sh
# Triage any report within minutes — all read-only:
docker compose ps                                   # which svc is down/unhealthy
docker compose logs web --tail=100                  # ERROR Request completed / Unhandled exception / fallback warnings
docker compose logs scheduler --tail=50             # tick failed / Search failed for user N / missed runs
curl -s localhost:8000/health; curl -s localhost:8000/ready   # degraded vs not_ready vs down
# Correlate: take X-Request-ID from the client response, grep it in web logs.
# Auth spikes: grep "WARNING.*Request completed" (401/422/404 shapes in probe table).
# LLM/doc-gen: grep -i "using fallback\|generation failed".
# Secrets hygiene: grep transcripts for eyJ / BEGIN blocks before sharing — never paste tokens.
```
