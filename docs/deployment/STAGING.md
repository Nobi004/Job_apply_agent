# Staging Environment (DEP-017)

> Staging mirrors prod topology at small scale. Separate everything: DB, R2 bucket, creds, host/project. Never prod data in staging, never staging creds in prod.

## Topology

| Layer | Staging | Prod |
|---|---|---|
| Frontend | Cloudflare preview deployment | `app.domain.com` |
| API | staging host/compose project `careeros-staging`, loopback `:8001` + Caddy/staging hostname | `api.domain.com` |
| DB | `careeros_staging` (volume `postgres-staging-data`) | `careeros` |
| Files | `careeros-files-staging` bucket | `careeros-files-prod` |
| Backups | staging prefix (not required durable) | `careeros-backups-prod` |
| Secrets | `/careeros/staging/*` | `/careeros/prod/*` |
| LLM | OpenRouter (same provider, usage-capped key) | OpenRouter |

## Bring-up

```bash
# on staging host (or same host, isolated project + ports)
docker compose -p careeros-staging -f docker-compose.yml -f docker-compose.staging.yml up -d
docker compose -p careeros-staging exec web alembic upgrade head
curl -sf http://127.0.0.1:8001/livez && curl -sf http://127.0.0.1:8001/ready
```

## Validation

Run the full lifecycle per `docs/release/STAGING_E2E_SCRIPT.md` (register → verify → login → OAuth → profile → upload → parse → ATS → job → application → doc-gen → scheduler → Telegram → restart → persistence → backup → restore), recording PASS/FAIL/PARTIAL/NOT TESTED per step in `docs/release/PRODUCTION_GO_LIVE.md`. Nothing critical silently omitted. Tear down with `down -v` only after evidence is recorded — staging volumes are disposable, prod volumes never are.
