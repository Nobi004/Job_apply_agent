# Production Go-Live Ledger (DEP-020)

> One row per gate. States: PASS / FAIL / PARTIAL / NOT TESTED. No PASS without evidence (log URL, SHA, screenshot, transcript). P0 FAIL = NO-GO.
> Branch: `chore/aws-cloudflare-production` (cut from green `develop`). Release confidence and blockers summarized at the bottom.

| Gate | State | Evidence | Owner | Blocking |
|---|---|---|---|---|
| Application CI (ruff/format/mypy/bandit/pip-audit/pytest) | NOT TESTED | Actions run URL: _pending_ | Platform | P0 |
| PostgreSQL-16 CI (migrate + single head + lifecycle) | NOT TESTED | Actions run URL: _pending_ | Platform | P0 |
| Alembic fresh migration (`current == 59bda3d505e9`) | NOT TESTED | `alembic current` output: _pending_ | Platform | P0 |
| Cloudflare frontend (Docker standalone behind proxy for beta; Workers after Next 15) | NOT TESTED | edge app URL + origin check: _pending_ | Full-stack | P0 |
| AWS backend deploy (SSM pipeline green) | NOT TESTED | Actions run URL + SHA: _pending_ | Platform | P0 |
| R2 (private buckets, signed URLs, ownership tests) | PARTIAL | `tests/test_storage_backends.py` passes locally (22 tests); live-bucket probe: _pending_ | Backend | P0 |
| DNS / TLS (`app.` + `api.` edge checks) | NOT TESTED | `dig` + `curl -I` transcripts: _pending_ | Platform | P0 |
| CORS (explicit origins, no `*`) | PARTIAL | `docker-compose.prod.yml` requires explicit `CORS_ORIGINS`; edge preflight probe: _pending_ | Full-stack | P0 |
| OAuth (prod redirect, no localhost) | NOT TESTED | Google console screenshot + login probe: _pending_ | Full-stack | P0 |
| LLM (OpenRouter explicit, fail-fast) | PARTIAL | `tests/test_llm_config_failfast.py` passes; live generation probe: _pending_ | Backend | P0 |
| Scheduler (replicas=1, restart/idempotency) | PARTIAL | `tests/test_prod_compose.py` singleton guards; live probe per `SCHEDULER_PROBE.md`: _pending_ | Backend | P0 |
| Telegram (single poller) | NOT TESTED | staging notify probe: _pending_ | Backend | P1 |
| Backup (nightly → R2, retention) | PARTIAL | `scripts/backup.sh` + `backup_cron.sh` + timer units exist; first nightly artifact: _pending_ | Platform | P0 |
| Restore (destructive drill proven) | NOT TESTED | `DISASTER_RECOVERY.md` drill transcript: _pending_ | Platform | P0 |
| Observability (`/livez`/`/health`/`/ready`, logs, Sentry) | PARTIAL | `tests/test_health_endpoints.py` passes; Sentry DSN set: _pending_ | Platform | P1 |
| Security (gitleaks clean, rotation, WAF) | PARTIAL | `SECRET_ROTATION.md` procedure; scan output: _pending_ | Security | P0 |
| Branch protection (`develop` + `main`) | NOT TESTED | ruleset JSON/screenshot: _pending_ | Release | P0 |
| Staging E2E (full lifecycle) | NOT TESTED | `STAGING_E2E_SCRIPT.md` results: _pending_ | Full-stack | P0 |
| Production smoke (post-cutover) | NOT TESTED | smoke transcript: _pending_ | Full-stack | P0 |
| Rollback (prev SHA + DB policy drilled) | PARTIAL | runbook + workflow rollback path exist; live rollback drill: _pending_ | Platform | P0 |

## Staging lifecycle results

| Step | Result | Notes |
|---|---|---|
| register / verify / login | NOT TESTED | |
| OAuth | NOT TESTED | |
| profile / resume upload / parse | NOT TESTED | |
| R2 persistence | NOT TESTED | |
| ATS / job / application / doc-gen | NOT TESTED | |
| scheduler / Telegram | NOT TESTED | |
| restart persistence | NOT TESTED | |
| backup / restore | NOT TESTED | |

## Verdict

```text
Release confidence: 45/100

P0 blockers:
- Live AWS host not yet provisioned (bootstrap script ready, not executed)
- Cloudflare DNS/TLS not yet cut over (records documented, not applied)
- Restore drill not yet executed against real backup
- Staging E2E not yet run
- Branch protection not yet verified in GitHub settings

P1 risks:
- Telegram live probe pending
- Sentry DSN unset
- LLM live generation probe pending (config fail-fast proven)
- Frontend on Workers deferred: adapter 1.x needs Next ≥15 (repo 14.2); 0.6.x ships CVE-2025-6087. Beta uses Docker standalone behind proxy.

Staging: NOT TESTED
Backup: PARTIAL (tooling exists, first artifact pending)
Restore: NOT TESTED
Production readiness: NO-GO (expected — infra code complete, live execution pending)

Recommended next action:
Provision AWS host via scripts/bootstrap_aws_host.sh, fetch SSM params,
run staging bring-up (docs/deployment/STAGING.md), then execute staging E2E.
```

## Cost centers (expected, beta)

- AWS: 1× `t3.small` + 30 GB gp3 + transfer (~single-digit $/mo after credits) + budget alerts at $20/$40.
- Cloudflare: R2 storage + ops + Workers requests (free-tier headroom, monitor dashboard weekly).
- LLM: OpenRouter per-key budget + `LLM_DAILY_BUDGET=5.00` app cap + per-user quotas.
