# Production Configuration Matrix (DEP-009)

> Source of truth for every env var. Names match `src/config.py` aliases exactly — no duplicates.
> Local defaults live in `.env.example`. Prod values live in SSM (`/careeros/prod/*`) or `/etc/careeros/.env.prod`, never in git.

| Variable | Dev default | Staging | Production (required?) | Fail-fast rule |
|---|---|---|---|---|
| `ENVIRONMENT` | `development` | `staging` | `production` ✅ | — |
| `DATABASE_URL` | `sqlite:///data/careeros.db` | PG staging URL ✅ | PG prod URL ✅ | prod rejects empty + SQLite (warn) |
| `POSTGRES_PASSWORD` | `change_me_in_production` | SSM ✅ | SSM ✅ | compose `:?` hard require |
| `DB_POOL_SIZE/MAX_OVERFLOW/TIMEOUT/RECYCLE` | `5/10/30/1800` | same | same/tuned | — |
| `REDIS_URL` | `redis://localhost:6379/0` | `redis://redis:6379/0` | `redis://redis:6379/0` | — |
| `JWT_SECRET_KEY` | empty (dev ok) | SSM ✅ | SSM ✅ | prod rejects empty |
| `SECRET_KEY` | empty (dev ok) | SSM ✅ | SSM ✅ | prod rejects empty |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | `60` | `60` | — |
| `LLM_PROVIDER` | `ollama` | `openrouter` | `openrouter` ✅ | prod compose `:?` |
| `LLM_MODEL` | empty | e.g. `openai/gpt-4o-mini` | pinned model ✅ | — |
| `LLM_API_KEY` | empty | — | provider key ✅ (openai/anthropic) | prod rejects if provider needs it |
| `OPENROUTER_API_KEY` | empty | SSM ✅ | SSM ✅ | prod rejects if provider openrouter/litellm and no key |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | n/a | must NOT be localhost ✅ | prod rejects localhost default |
| `LLM_MAX_TOKENS/TEMPERATURE/DAILY_BUDGET/CACHE` | `2000/0.7/5.00/true` | same | same (budget enforced) | — |
| `STORAGE_BACKEND` | `local` | `r2` (staging bucket) | `r2` ✅ | prod rejects non-`r2` |
| `LOCAL_STORAGE_ROOT` | `data` | n/a | n/a (dev/tests) | — |
| `R2_ACCOUNT_ID` | empty | SSM ✅ | SSM ✅ | prod rejects empty |
| `R2_ACCESS_KEY_ID` | empty | SSM ✅ | SSM ✅ | prod rejects empty |
| `R2_SECRET_ACCESS_KEY` | empty | SSM ✅ | SSM ✅ | prod rejects empty |
| `R2_BUCKET_NAME` | empty | staging bucket ✅ | prod bucket ✅ | prod rejects empty |
| `R2_ENDPOINT` | empty | auto-derived | auto-derived/custom | optional |
| `GOOGLE_CLIENT_ID` | empty (disabled) | staging OAuth ✅ | prod OAuth ✅ | — |
| `GOOGLE_CLIENT_SECRET` | empty | SSM ✅ | SSM ✅ | — |
| `GOOGLE_REDIRECT_URI` | `http://localhost:8000/auth/google/callback` | staging callback ✅ | `https://api.domain.com/...` ✅ | must exactly match console |
| `FRONTEND_URL` | `http://localhost:3000` | staging URL ✅ | `https://app.domain.com` ✅ | prod compose `:?` |
| `CORS_ORIGINS` | `http://localhost:3000` | staging origins ✅ | prod origins, no `*` ✅ | prod compose `:?` |
| `TELEGRAM_ENABLED` | `false` | `true` | `true` | — |
| `TELEGRAM_BOT_TOKEN` | empty | SSM ✅ | SSM ✅ | compose web/bot `:?` |
| `TELEGRAM_BOT_USERNAME` | empty | bot username | bot username | — |
| `TELEGRAM_CHAT_ID` | empty | ops chat | ops chat | notify only |
| `SCHEDULER_INTERVAL_MINUTES` | `5` | `5` | `5` | — |
| `SENTRY_DSN` | empty | staging DSN | prod DSN (recommended) | — |
| `LOG_JSON/LOG_LEVEL/LOG_FILE` | `false/INFO/empty` | `true/INFO/empty` | `true/INFO/empty` | prod overlay forces `LOG_JSON=true` |
| `NEXT_PUBLIC_API_URL` | `/api` | `/api` (rewrite) | `/api` (rewrite) | build-time; never a secret |
| `APIFY_TOKEN/SMTP_*` | empty/defaults | as needed | as needed | optional integrations degrade gracefully only by design |

## Audit notes (verified 2026-09-15)

- Every `${VAR}` in `docker-compose.yml` + `docker-compose.prod.yml` has a `src/config.py` alias except `POSTGRES_PASSWORD` (compose-only DB bootstrap secret — passed through to `DATABASE_URL`, never read by app code) and `SCHEDULER_INTERVAL_MINUTES` (read via `os.getenv` in `src/worker/scheduler.py`).
- `SECRET_KEY` vs `JWT_SECRET_KEY`: both fail-fast in prod (legacy + current). Do not remove either without an auth audit.
- `TELEGRAM_CHAT_ID` is notify-only (used by workflows/scripts), not app config.
- Frontend `NEXT_PUBLIC_*`: only `NEXT_PUBLIC_API_URL` exists — audit passes, no secrets in browser bundle.
- Compose base still defaults `LLM_PROVIDER=ollama` / localhost CORS — dev-only. Prod overlay overrides with `:?` hard requires. Never deploy prod with base file alone.
