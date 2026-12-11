# CareerOS

A personal career assistant for job seekers. CareerOS finds remote jobs, explains how well each one fits your profile, checks your resume for ATS fit, and tracks every application and networking follow-up in one place. It never applies to jobs on your behalf.

Built for the TechArenaX Vibe Coding Challenge (Season 01), Career & Work Productivity category.

## Try it

- **Live app:** https://careeros-seven-eta.vercel.app
- **Judge demo:** open the login page and click **Try the judge demo account**. No password needed. The account contains sample data.
- **Staff panel:** `/admin/login` (separate staff credentials; not needed for the demo)

## What it does

| Area | Features |
|---|---|
| Job discovery | On-demand search across remote job sources, saved jobs, ignored jobs, match scores |
| Resume | Upload PDF, DOCX or TXT; parse contact details and skills; ATS keyword and section check; skill-gap analysis |
| Applications | Track status from discovery through interview and offer; lifecycle and outcome views |
| Outreach | Networking contacts, follow-up reminders, interview-prep templates |
| Insights | Career home dashboard, funnel and response analytics |
| Notifications | Optional Telegram connection for job digests |
| Connectors | OAuth-protected API for AI assistants (MCP and ChatGPT Actions); see [docs/integrations](docs/integrations) |

### Limits in the free setup

- Job search runs on demand. Continuous monitoring is off.
- Resume feedback and matching use local rules, not a paid AI model.
- Resume and cover-letter generation with AI are disabled.
- Tracking an application does not submit it to the employer. Apply through the original listing.
- Job listings come from public feeds and can be delayed.

## Architecture

```
Browser ──► Next.js frontend (Vercel)
                │  /api/* rewrite (server side)
                ▼
          FastAPI backend (Docker: web, scheduler, bot)
                │
        ┌───────┼────────────┐
        ▼       ▼            ▼
    PostgreSQL  Redis   Local resume storage
```

- **Backend:** FastAPI, SQLAlchemy, Alembic migrations, Python 3.11
- **Frontend:** Next.js 14 (App Router), React 18, Tailwind CSS
- **Background work:** scheduler container for searches; Telegram bot container
- **Auth:** Google sign-in; short-lived access tokens with refresh tokens; OAuth 2.0 with PKCE for connectors

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/USER_FLOW.md](docs/USER_FLOW.md).

## Run locally

### Backend

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then fill in the values you need
uvicorn src.api.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev                        # http://localhost:3000
```

### Docker (full stack)

```bash
cp .env.example .env
docker compose -f docker-compose.dev.yml up --build
```

## Configuration

Set these in `.env` (backend) and `frontend/.env.local` (frontend). Never commit real values.

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Database connection string |
| `JWT_SECRET_KEY` | Signs access tokens. Required in production |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | Google sign-in |
| `FRONTEND_URL`, `CORS_ORIGINS` | Where the frontend runs |
| `TELEGRAM_ENABLED`, `TELEGRAM_BOT_TOKEN` | Optional Telegram digests |
| `LLM_PROVIDER`, `OPENROUTER_API_KEY` | Optional AI features (off in the free setup) |
| `STORAGE_BACKEND`, `ALLOW_LOCAL_STORAGE` | Where uploaded resumes are stored |
| `DEMO_LOGIN_ENABLED` | `true` enables the judge demo sign-in endpoint. Keep `false` in production unless you need it |
| `NEXT_PUBLIC_DEMO_LOGIN` (frontend) | `true` shows the judge demo button on the login page |
| `NEXT_PUBLIC_API_URL` (frontend) | API base path; defaults to `/api` |

The full list is in [.env.example](.env.example).

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

On Windows, a few `tests/test_ai_core.py` cache tests can fail during temp-folder cleanup because SQLite files stay open. The application behavior they check passes. See [docs/PROJECT_VERIFICATION_REPORT.md](docs/PROJECT_VERIFICATION_REPORT.md).

CI runs lint and tests on every pull request and push to `main`. The full suite runs nightly.

## Deployment

- **Backend:** Docker Compose on a VPS (`docker-compose.yml` with `docker-compose.pipra.yml`). A GitHub Actions workflow deploys `main` after CI passes, checks `/health`, and rolls back on failure.
- **Frontend:** Vercel, root directory `frontend/`, with `/api/*` proxied to the backend through `BACKEND_URL`.
- Deployment guides are in [docs/deployment](docs/deployment).

## Project status

Verified on the live site on 2026-12-11. Full results and known issues: [docs/PROJECT_VERIFICATION_REPORT.md](docs/PROJECT_VERIFICATION_REPORT.md).

**Known issues**
- Job detail score breakdown shows zeros for every category.
- An empty search keyword list returns no results without guidance.
- Users are sent back to login about an hour after signing in (no silent token refresh).
- Backend traffic from the frontend uses plain HTTP until a domain and TLS are added.

## Security

- Do not commit secrets. `.env` files are ignored by git; `.gitleaks.toml` and `.secrets.baseline` are configured for scanning.
- Report security issues privately to the maintainer instead of opening a public issue.

## License

MIT. See [LICENSE](LICENSE).
