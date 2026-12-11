# CareerOS

CareerOS is a career workspace for job seekers. It searches several job sources, scores each listing against your profile, tracks your applications, checks your resume against a role, and keeps your outreach organised. It does not apply to jobs for you.

Built for the **TechArenaX Vibe Coding Challenge, Season 01**, under the Empower People theme (Career & Work Productivity). Team: **Q-Bit Coders (TAX-018)**.

[![CI](https://github.com/Nobi004/Job_apply_agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Nobi004/Job_apply_agent/actions/workflows/ci.yml)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Try it

**Live app:** https://careeros-seven-eta.vercel.app/

**For judges:** open the link, click **Sign in**, then **Try the judge demo account**. No password is needed. You land on Career Home with sample data already in the account.

The judge account is a shared, sample-data account. Please don't enter personal information in it.

---

## What it does

| Area | What you can do | Notes |
| --- | --- | --- |
| Jobs | Browse listings, open details, save or ignore jobs | Listings come from the sources below |
| Search | Run **Search Now** on demand, or set a **Daily** or **Every 2 Days** schedule | Search Now takes about 30 to 40 seconds |
| Fit scores | See a Role, Skill, Experience and other breakdown for each job | Shared listings show an overall score only (see Limitations) |
| Applications | Track an application through its stages | Tracking does not send anything to the employer |
| Resume | Upload a resume and run an ATS keyword check against a role | Rule-based, no AI provider |
| Outreach | Keep contacts and draft outreach messages | |
| Analytics | See your pipeline and conversion numbers | Shows zeros until you have applications |
| Telegram | Connect Telegram for digest messages | Optional |
| Sign-in | Google sign-in, plus the judge demo account | |

### Job sources

Searches query the sources you enable in Search settings. The supported sources are RemoteOK, Remotive, YC Work at a Startup, Wellfound, StartupJobs, LinkedIn (Bangladesh), Facebook Groups, and BDTechJobs.

### Fit scoring

Each job gets ten fit values, combined into one score with these weights:

| Factor | Weight | Factor | Weight |
| --- | --- | --- | --- |
| Role fit | 20% | Seniority fit | 10% |
| Skill fit | 20% | Location fit | 8% |
| Experience fit | 15% | Compensation fit | 7% |
| Domain fit | 5% | Company fit | 5% |
| Sponsorship fit | 5% | Career growth | 5% |

Search Now results use a simpler keyword estimate: a role term in the title, and the share of your skills that appear in the description.

---

## Not included

- **Automatic applications.** CareerOS never submits an application to an employer. You apply through the original listing.
- **AI generation in the free tier.** The backend has AI provider settings, but resume and cover-letter generation are not available to free-tier users.
- **Email sign-up, password recovery and paid plans.** These are turned off in the deployed app.
- **Per-user scores on shared listings.** Scraper listings are stored once for all users, so their breakdown is hidden. The overall score still ranks them.

---

## Limitations

- Search Now fit values are keyword estimates, not the full matching model.
- Listings from the Remotive feed are delayed by about 24 hours, and the feed refreshes at most every six hours.
- The full automated test suite has 13 Windows-only failures caused by SQLite file locks. The Linux CI workflow covers the deployed paths. The SQLite removal is planned after the competition.
- The backend runs as one instance on a single VPS. It isn't built for high traffic.

---

## Architecture

```
Browser
   │
   ▼
Vercel (Next.js 14 frontend)
   │  /api/* is rewritten to the backend (BACKEND_URL)
   ▼
Reverse proxy on the VPS
   │
   ▼
Docker Compose on the VPS
   ├── web        FastAPI backend (migrations run on start)
   ├── scheduler  runs scheduled searches for accounts with a schedule
   ├── bot        Telegram worker
   ├── postgres   PostgreSQL 16 (production database)
   └── redis      rate limiting and cache
```

The frontend calls `/api/...`, and Next.js forwards those calls to the backend. The backend routes have no `/api` prefix, for example `/auth/login` and `/search/now`.

### Stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 14, React 18, Tailwind CSS, TypeScript |
| Backend | FastAPI, SQLAlchemy 2, Pydantic v2 |
| Database | PostgreSQL 16 in production; SQLite for local runs and tests |
| Migrations | Alembic |
| Scheduling | APScheduler |
| Sign-in | Google OAuth, JWT access and refresh tokens |
| Deployment | Vercel (frontend), Docker Compose on a VPS (backend), GitHub Actions |

---

## Repository layout

```
Job_apply_agent/
├── src/
│   ├── api/            FastAPI app and routes (auth, jobs, search, applications, ...)
│   ├── models/         SQLAlchemy models
│   ├── search/         Search service, strategy, and job-source scrapers
│   ├── matching/       Fit scorer, ranker and deduplication
│   ├── scheduler/      Scheduled search runner
│   ├── alerts/         Telegram alerts and digests
│   └── integrations/   MCP connector and OAuth
├── frontend/           Next.js app (src/app pages, src/components, src/lib/api.ts)
├── alembic/            Database migrations
├── tests/              pytest suite
├── docs/               Deployment notes and reports
├── docker-compose.yml          Base services
├── docker-compose.dev.yml      Local ports for development
├── docker-compose.pipra.yml    Production overlay for the VPS
├── Dockerfile          Backend image
└── Dockerfile.frontend Frontend image
```

---

## Run it locally

### Option 1: Docker Compose

```bash
git clone https://github.com/Nobi004/Job_apply_agent.git
cd Job_apply_agent
cp .env.example .env
# Set JWT_SECRET_KEY and POSTGRES_PASSWORD in .env
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
```

The API is on http://localhost:8000 (docs at `/docs`). Check `docker-compose.dev.yml` for the frontend port.

### Option 2: Run the pieces yourself

```bash
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env
uvicorn src.api.main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

The frontend reads `BACKEND_URL` (default `http://localhost:8000`) to know where to send `/api` requests.

### Database migrations

```bash
alembic upgrade head
```

---

## Configuration

Copy `.env.example` to `.env` and fill in the values you need. The main ones:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL URL in production. Defaults to SQLite for local runs. |
| `JWT_SECRET_KEY` | Signs access tokens. Required. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime. The frontend refreshes expired tokens. |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | Google sign-in |
| `FRONTEND_URL`, `CORS_ORIGINS` | Where the frontend is served, and which origins may call the API |
| `DEMO_LOGIN_ENABLED` | Set to `true` on the backend to allow the judge demo sign-in. Off by default. |
| `NEXT_PUBLIC_DEMO_LOGIN` | Set to `true` on the frontend to show the judge demo button |
| `BACKEND_URL` | Frontend only. The backend that the `/api` rewrite forwards to. |
| `FREE_DEMO_PASSWORD` | Password for the shared free-demo account. A random value is used if unset. |
| `TELEGRAM_ENABLED`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME` | Optional Telegram integration |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `OPENROUTER_API_KEY` | AI provider settings. The free tier does not use them. |
| `STORAGE_BACKEND`, `LOCAL_STORAGE_ROOT` | Where resume files are stored |
| `BILLING_ENABLED` | Keep `false` for the free deployment |
| `LOG_LEVEL`, `LOG_JSON` | Logging |

Never commit `.env` or any file that contains real secrets.

---

## Tests

```bash
pytest tests/ -q
```

Lint and type checks:

```bash
flake8 src/ --max-line-length=88
cd frontend && npm run lint && npm run typecheck
```

The last full run was on Windows and gave 1376 passed, 13 failed, and 2 skipped. All 13 failures are SQLite file-lock errors during temp-directory cleanup. The deployed paths are covered by the Linux CI workflow.

---

## Deployment

- **Backend:** when CI passes on `main`, `deploy-backend.yml` updates the code on the VPS, rebuilds the `web` and `scheduler` containers, and waits for `/health` to respond. If the check fails, it rolls back to the previous commit.
- **Frontend:** deployed to Vercel from the repository with `vercel --prod`. Production variables live in the Vercel project.
- **Nightly:** `nightly.yml` runs the full test suite every day.

To deploy the backend by hand, run `docker compose -f docker-compose.yml -f docker-compose.pipra.yml up -d --build web scheduler` on the server.

---

## Security notes

- The judge demo account has a random, unused password. It can only be entered through the demo sign-in path, and only while `DEMO_LOGIN_ENABLED=true`.
- Passwords are hashed. Access tokens expire, and refresh tokens rotate on every use.
- The free-demo password is read from `FREE_DEMO_PASSWORD`.
- A shared demo password appeared in earlier commits of this repository. If any deployment still uses it, rotate it.

If you find a security issue, report it privately through a GitHub security advisory rather than a public issue.

---

## Documentation

- [Project verification report](docs/PROJECT_VERIFICATION_REPORT.md): what was checked on the live app.
- [Connector readiness audit](docs/ANTHROPIC_DIRECTORY_READINESS.md): the connector's status against Anthropic's directory requirements.
- [Architecture](docs/ARCHITECTURE.md) and [user flow](docs/USER_FLOW.md).

---

## License

MIT. See [LICENSE](LICENSE).
