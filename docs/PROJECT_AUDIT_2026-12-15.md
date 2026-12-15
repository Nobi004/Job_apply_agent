# CareerOS: project audit (2026-12-15)

Snapshot of the project as of `main` at `237ba8e` (after PR #31). Facts come from the repository and the work done in this session. Items marked **not verified** were not re-checked in this audit.

## 1. Summary

CareerOS is live in a split deployment:

- **Frontend:** Next.js on Vercel (`https://careeros-seven-eta.vercel.app`). Vercel rewrites `/api/*` to the backend.
- **Backend:** FastAPI + Postgres 16 + Redis + a scheduler, running on a Pipra VPS (`2.28.69.247`) behind Caddy on port 8080.
- **Sign-in:** Google sign-in works end to end. Email/password sign-up and login are hidden on the live site, because the verification codes (OTP) are never delivered.
- **Deploy:** CI runs on every PR and push to `main`. A successful CI run on `main` triggers an automatic backend deploy with a health gate and rollback.

The project works for the paths that matter most today (Google sign-in, the workspace, the deploy pipeline). The biggest gaps are email delivery, the size of the test suite, some SQLite-only SQL that may break on Postgres, and a few security cleanups.

## 2. Scope and size

| Area | Size |
|---|---|
| Backend Python (`src/`) | 258 files, about 38,000 lines |
| Frontend TypeScript (`frontend/src/`) | 62 files, about 9,000 lines |
| Backend routes | 214 route handlers across 25 route modules |
| Frontend pages | 28 pages (auth, dashboard, admin) |
| Tests | 131 files, 1,385 test functions |
| Database migrations (Alembic) | 30 revisions, single head |
| Docs | 48 files under `docs/` |

## 3. Architecture

```
Browser -> Vercel (Next.js)
             |  /api/* rewrite (BACKEND_URL)
             v
           Caddy :8080 (VPS)
             |
             v
           web (FastAPI, 127.0.0.1:8010)  ->  postgres 16, redis
           scheduler (background jobs)    ->  postgres, redis
           bot (Telegram, disabled)
```

- Compose: `docker-compose.yml` (base) plus `docker-compose.pipra.yml` (VPS overlay with `:?` guards, `RUN_MIGRATIONS` gating, and loopback-only ports).
- Storage: `STORAGE_BACKEND=local` on the VPS, enabled explicitly with `ALLOW_LOCAL_STORAGE=true`.

## 4. Health by area

Ratings: **Good** (works, low risk), **Fair** (works with known gaps), **Poor** (broken or high risk).

| Area | Rating | Notes |
|---|---|---|
| Google sign-in | Good | Works end to end on the live site (verified in the browser). The OAuth client secret was exposed in chat and must be rotated (see section 6). |
| Email/password auth | Poor | Sign-up sends an OTP, but SMTP is not configured on the VPS, so no code arrives. The form is hidden on the live site. |
| Frontend build and UI | Good | Lint, typecheck and build pass in CI. The login and sign-up pages now show only Google sign-in. The Google logo change is merged to `main`. |
| Backend API | Fair | 214 routes. The health endpoint returns `database: connected`. Not all routes were re-tested in this audit. |
| Database and migrations | Fair | 30 migrations, single head, and CI checks a fresh Postgres 16 upgrade. Some runtime SQL is SQLite-only (see section 5). |
| Deploy pipeline | Good | Automatic backend deploy after CI on `main`, with a health gate and rollback. The `production` environment and SSH access work. |
| CI (PR gate) | Good | Lint, deploy-critical tests (about 10 s), frontend checks, migrations on Postgres, Docker build. |
| Full test suite | Poor | Takes more than 15 minutes serially on Windows (it was stopped by a timeout). Parallel runs (`pytest-xdist`) fail because test files share SQLite files. It runs nightly only, so it does not block deploys. |
| Telegram bot | Poor / disabled | `TELEGRAM_BOT_TOKEN` is a placeholder. The bot is not running. A fix to pass `TELEGRAM_ENABLED` into containers is merged (PR #31). |
| Observability | Fair | Health endpoint exists. No alerting or uptime monitoring was found in this audit (**not verified**). |
| Backups | Poor | Not enabled on the VPS, per the user. |
| Documentation | Fair | Deployment guide and a README rewrite (PR #30) exist. Some older docs describe the removed Render/AWS/Azure paths. |

## 5. Risks, ranked

1. **Email delivery is not configured (high).** Sign-up and password reset depend on SMTP. Without it, new users cannot verify email, and the email forms are hidden. Fix: configure a sender (Gmail app password or a transactional provider), make missing SMTP fail loudly in production, and add tests.
2. **Exposed secret (high).** The Google client secret was pasted into this chat. It must be rotated in Google Cloud and the old one deleted. This is still open.
3. **SQLite-only SQL in runtime code (high).** `src/db.py` and `src/api/free_demo.py` reference SQLite-specific syntax (`datetime('now')`, `sqlite_master`, `PRAGMA`). Migrations were fixed for Postgres, but these paths may fail on Postgres. **Not verified** which features they affect.
4. **Test suite is slow and not reliable locally (medium).** `test_api.py` alone took more than 110 seconds. Parallel runs collide on SQLite. Nightly CI is the safety net, but its latest full result was not confirmed in this audit.
5. **Deploy user has broad rights (medium).** The `deploy` user is in the `docker` group, which is effectively root on the host. The user owns `/opt/careeros`. This is acceptable for a single-owner VPS, but it should be narrowed later (for example with rootless Docker or a restricted command).
6. **No backups (medium).** Postgres data on the VPS has no backup schedule.
7. **Telegram bot disabled (low).** It is a feature gap, not a regression.
8. **Repo hygiene (low).** An untracked `.vercel/` folder is in the working tree and should be git-ignored. Some local branches were removed, and remote branches are many and stale (for example `codex/azure-free-demo`, `chore/aws-cloudflare-production`). Pruning them would make the repo easier to navigate.

## 6. Open items

- Rotate the Google client secret in Google Cloud and delete the old one (exposed in chat).
- Configure SMTP on the VPS, then restore the email sign-up and login forms and test OTP end to end.
- Enable backups for Postgres on the VPS.
- Confirm the latest nightly full-suite run on `main` is green. **Not verified.**
- Review `src/db.py` and `src/api/free_demo.py` for SQLite-only SQL and fix or gate it.
- Decide whether to restore the Telegram bot, and set `TELEGRAM_BOT_TOKEN` if so.

## 7. What is already fixed

- CI split into a fast PR gate and a nightly full suite (PR #21).
- Deploy without `sudo` and with the correct ownership on the VPS (PR #22).
- Google-only sign-in on login and sign-up, then the Google logo (PR #23 and the logo commit).
- Telegram enabled flag passed into containers (PR #31).
- Migration fixes for Postgres (boolean and timestamp literals).
- Stale score assertion updated to match the matching logic.

## 8. Suggested next steps for the improvement plan

1. **Security first:** rotate the Google secret, enable backups, and narrow the deploy user's rights.
2. **Make email work:** configure SMTP, add loud failure in production, and add OTP tests. Then restore email auth.
3. **Fix Postgres parity:** replace SQLite-only SQL in runtime code, and add a CI check that runs the affected paths on Postgres.
4. **Make tests fast:** mark the slow files, remove duplicates, and aim for a PR gate under a few minutes that covers auth, migrations and the main API paths.
5. **Clean the repo:** prune stale branches, ignore `.vercel/`, and remove docs that describe retired deployments.
6. **Product and ops:** decide on the Telegram bot, add uptime monitoring, and write a short runbook for deploys and rollbacks.

## 9. Not verified in this audit

- Full pytest run on `main` (the latest nightly result).
- Behaviour of every API route and every dashboard page on the live site.
- Open pull requests on GitHub (the `gh` CLI is not authenticated in this environment).
- Backend Postgres compatibility of each SQLite-only code path.
