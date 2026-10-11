# CareerOS — Personalized Job Discovery Platform

An AI-powered career agent that discovers, ranks, explains, and tracks job opportunities personalized to your profile. Not an "apply everywhere" bot — a personal career agent that understands your skills, preferences, and career goals.

[![CI](https://github.com/Nobi004/Job_apply_agent/actions/workflows/deploy-azure-demo.yml/badge.svg)](https://github.com/Nobi004/Job_apply_agent/actions/workflows/deploy-azure-demo.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Current free Azure deployment

Live website: **[CareerOS](https://careeros-app.azurewebsites.net/)**.

| Entry point | Link | Access |
| --- | --- | --- |
| Landing page | [careeros-app.azurewebsites.net](https://careeros-app.azurewebsites.net/) | Public |
| Customer login | [Sign in](https://careeros-app.azurewebsites.net/login) | Google account |
| Career workspace | [Career Home](https://careeros-app.azurewebsites.net/career-home) | Signed-in customer |
| Staff panel | [Admin login](https://careeros-app.azurewebsites.net/admin/login) | Separate staff credentials; customer Google login does not grant staff access |

Use this address when sharing the platform. Earlier `careeros` and
`careeros-demo-ui-nobi` addresses are historical; a legacy redirect cutover has
not been verified. The backend app is `careeros-api-nobi`; the frontend proxies
customer API requests through `/api`.

The maintained CareerOS application is synchronized on `main` and
`codex/azure-free-demo`. Azure deploys from `codex/azure-free-demo`; pushes and
pull requests on `main` run the same free-app build checks without deploying.
AWS and Render deployment workflows are manual-only.

GitHub Actions uses passwordless Azure OIDC and deploys the existing backend and
`careeros-app` frontend. The current frontend's scoped Website Contributor
permission is configured. Application secrets stay in Azure app settings and
are excluded from repository artifacts. The workflow checks F1 hosting, HTTPS,
disabled billing, tests, lint, types and production builds before deployment,
then restarts the apps and verifies release revisions and health.

The live app uses Azure F1, SQLite, included local resume storage, on-demand
Remotive search, local ATS/skill analysis, interview templates and Telegram.
Paid AI, billing, continuous scheduling and automatic application submission
are disabled. Free hosting quotas and the documented feature limits apply.

### What works in the live free app

- Google sign-in, personal profile and preference updates.
- Job browsing/details, saved jobs, unsaving and ignored-job persistence.
- On-demand Remotive searches and connected Telegram test messages/digests.
- Resume uploads/parsing, local heuristic ATS and skill-gap analysis.
- Interview preparation templates, outreach drafts, contacts and follow-ups.
- Manual application tracking, lifecycle views and scoped personal analytics.

Tracking an application does **not** submit it to an employer. Apply through the
listing's original source. Free searches use a cached Remotive feed, with listings
delayed by 24 hours and public-feed refreshes at most every six hours. Analysis
uses local rules/templates rather than a paid AI model. Resume files use the
app's persistent local storage; Azure Blob Storage is not used by this deployment.

Email/password customer registration, password recovery, email delivery, paid
AI resume/cover-letter generation, continuous workers and automatic schedules
remain unavailable. Azure F1 and GitHub Actions allowances have quotas; this is
not a guarantee of unlimited capacity or uninterrupted availability.

### Latest verified release — October 11, 2026

Application commit `ed23e1d72037b02c7a491a0d923edb7634198999` passed
[build and deployment](https://github.com/Nobi004/Job_apply_agent/actions/runs/38126074197).
Both live release markers matched that commit and API health passed. Validation
included 51 Python and 15 frontend regression cases, lint, type checks and a
production build. Browser checks exercised the customer workflows above,
including populated analytics, a fictional resume upload and Telegram delivery
requests. Authenticated staff browser testing remains pending. These checks do
not establish perfect reliability or exhaustive coverage of all source modules.

Documentation-only commits may be newer than the deployed application revision.
Use [the frontend release marker](https://careeros-app.azurewebsites.net/demo-release.json)
and [the proxied backend release marker](https://careeros-app.azurewebsites.net/api/demo/release)
to identify the deployed code.

See [Azure setup](docs/deployment/AZURE_FREE_DEMO.md),
[CI/CD](docs/deployment/AZURE_CICD.md),
[earlier feature audit](docs/deployment/MANUAL_AUDIT_2026-10-11.md), and
[code comparison](docs/deployment/CODE_PARITY_2026-10-11.md).
The earlier audit and migration records describe historical states; the verified
release summary above records the later fixes and current frontend CI target.
For reusable context in another AI tool, see [the project memory prompt](docs/PROJECT_CONTEXT.md).
The architecture below also describes full-platform modules that are not
all enabled in the free Azure deployment.

## Architecture

```
                 ┌──────────────────┐
                 │      USER        │
                 └────────┬─────────┘
                          │
                          ▼
                ┌──────────────────┐
                │ Career Profile   │
                │ Preferences      │
                └────────┬─────────┘
                         │
                         ▼
                ┌──────────────────┐
                │ Search Strategy  │
                └────────┬─────────┘
                         │
             ┌───────────┼───────────┐
             ▼           ▼           ▼
          LinkedIn    Remotive    Wellfound
             │           │           │
             └───────────┼───────────┘
                         ▼
                ┌──────────────────┐
                │ Normalization    │
                └────────┬─────────┘
                         ▼
                ┌──────────────────┐
                │ Deduplication    │
                └────────┬─────────┘
                         ▼
                ┌──────────────────┐
                │ Personal Ranking │
                └────────┬─────────┘
                         ▼
                ┌──────────────────┐
                │ Job Memory       │
                └────────┬─────────┘
                         │
              ┌──────────┴──────────┐
              ▼                     ▼
        Telegram Digest         Dashboard
              │                     │
              └──────────┬──────────┘
                         ▼
                   User Feedback
                         │
                         ▼
                Application Prep
                         │
                  ┌──────┴──────┐
                  ▼             ▼
               Resume      Cover Letter
                  │             │
                  └──────┬──────┘
                         ▼
                  User Applies
                         │
                         ▼
                 Application Tracker
```

## Full-platform features (source modules)

This section describes the broader codebase. It is not the live free feature
list; use **What works in the live free app** above for deployment availability.

### Personalized Search Engine
- **8 Job Sources** — LinkedIn, Remotive, Wellfound, YC Work at a Startup, RemoteOK, StartupJobs, Facebook Groups, BDTechJobs
- **SearchStrategy Builder** — Synonym expansion, keyword optimization from your profile
- **10-Factor Scoring** — Role fit, skill match, experience, seniority, location, compensation, domain, company preference, sponsorship, career growth
- **Deduplication** — Exact hash + fuzzy similarity matching across sources
- **Job Memory** — Tracks what you've seen, saved, ignored, or applied to

### Telegram Integration
- **Deep Link Connection** — Connect your Telegram account with one click
- **Personalized Digest** — Daily job matches with skill gaps and explanations
- **Interactive Actions** — Save, ignore, or prepare application directly from Telegram

### Application Workspace
- **Document Generation** — AI-powered resume and cover letter generation per job
- **Status Tracking** — Full lifecycle: discovered → matched → saved → preparing → applied → interview → offer
- **Download Center** — Export resume/cover letter as PDF or DOCX

### Scheduler
- **Automated Searches** — Daily or every-2-days search runs
- **User Timezone** — Searches run at your preferred hour
- **Duplicate Protection** — Prevents concurrent search runs for the same user

### Dashboard
- **Profile Management** — Skills, experience, career preferences
- **Search Settings** — Frequency, sources, keywords, minimum match score
- **Job Browser** — Grid view with match scores, save/ignore actions
- **Application Tracker** — Status updates, document generation, notes

## Quick Start

### Docker Compose (Recommended)

```bash
git clone https://github.com/Nobi004/Job_apply_agent.git
cd Job_apply_agent

cp .env.example .env
# Edit .env with your API keys (at minimum: JWT_SECRET_KEY, TELEGRAM_BOT_TOKEN)

docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
# API:  http://localhost:8000
# Docs: http://localhost:8000/docs
# Frontend: http://localhost:3000
# (Host ports live in docker-compose.dev.yml only — the base file publishes
# nothing so dev bindings can never leak into prod/staging overlays.)
```

**Services:**
| Service | Port | Description |
|---------|------|-------------|
| `postgres` | 5432 | PostgreSQL 16 database |
| `redis` | 6379 | Redis 7 cache/rate-limiting |
| `web` | 8000 | FastAPI backend |
| `frontend` | 3000 | Next.js 14 dashboard |
| `bot` | — | Telegram bot worker |

### Local Development

```bash
git clone https://github.com/Nobi004/Job_apply_agent.git
cd Job_apply_agent

pip install -r requirements.txt
pip install -r requirements-dev.txt

cp .env.example .env
# Edit .env with your API keys

# Run FastAPI server
uvicorn src.api.main:app --reload --port 8000

# Run Next.js frontend (separate terminal)
cd frontend
npm install
npm run dev
```

## Full-platform API Reference

These routes describe full-platform interfaces. Some are disabled or replaced
in free mode; their presence here does not establish live availability.

### Authentication
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/auth/register` | POST | Create account |
| `/api/auth/login` | POST | Get JWT token |
| `/api/auth/me` | GET | Get current user |

### Profile
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/profile/` | GET | Get candidate profile |
| `/api/profile/` | POST | Create/update profile |
| `/api/profile/skills` | GET | List skills |
| `/api/profile/skills` | POST | Add skill |
| `/api/profile/experience` | GET | List experience |
| `/api/profile/experience` | POST | Add experience |
| `/api/profile/preferences` | GET | Get career preferences |
| `/api/profile/preferences` | POST | Update preferences |
| `/api/profile/search-settings` | GET | Get search preferences |
| `/api/profile/search-settings` | POST | Update search preferences |

### Search
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/search/now` | POST | Trigger manual search |
| `/api/search/runs` | GET | Search run history |
| `/api/search/runs/{id}` | GET | Get specific run details |
| `/api/search/metrics` | GET | Search metrics and source health |
| `/api/search/scheduler/health` | GET | Scheduler status |
| `/api/search/jobs/{id}/save` | POST | Save a job |
| `/api/search/jobs/{id}/ignore` | POST | Ignore a job |
| `/api/search/jobs/{id}/open` | POST | Mark job as opened |

### Applications
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/applications/` | GET | List all applications |
| `/api/applications/` | POST | Create application |
| `/api/applications/{id}` | GET | Get application details |
| `/api/applications/{id}/status` | PATCH | Update status |
| `/api/applications/{id}/generate-resume` | POST | Generate tailored resume |
| `/api/applications/{id}/generate-cover-letter` | POST | Generate cover letter |
| `/api/applications/{id}/download/{doc_type}` | GET | Download document |

### Telegram
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/telegram/status` | GET | Connection status |
| `/api/telegram/deep-link` | GET | Get deep link URL |
| `/api/telegram/disconnect` | POST | Disconnect Telegram |
| `/api/telegram/settings` | GET | Get notification settings |
| `/api/telegram/settings` | POST | Update settings |
| `/api/telegram/test` | POST | Send test message |
| `/api/telegram/send-digest` | POST | Send digest now |

### Dashboard
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/dashboard/stats` | GET | Dashboard statistics |
| `/api/dashboard/pipeline` | GET | Application pipeline |
| `/api/dashboard/activity` | GET | Recent activity |

### Other
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/version` | GET | API version |
| `/metrics` | GET | Event metrics (auth required) |
| `/api/billing/subscription` | GET | Get subscription |
| `/api/billing/subscribe` | POST | Subscribe to plan |
| `/api/billing/cancel` | POST | Cancel subscription |
| `/api/ats/scan` | POST | Scan resume against job |
| `/api/ats/optimize` | POST | Get optimization suggestions |
| `/api/ats/skill-gap` | POST | Analyze skill gaps |
| `/api/intelligence/market/analyze` | POST | Market analysis |
| `/api/intelligence/negotiate` | POST | Salary negotiation |
| `/api/intelligence/trends/analyze` | POST | Skill trends |
| `/api/outreach/generate` | POST | Generate outreach |
| `/api/outreach/linkedin/plan` | POST | LinkedIn strategy |

## Project Structure

```
Job_apply_agent/
├── src/
│   ├── api/                   # FastAPI application
│   │   ├── main.py            # App entry point, middleware, lifespan
│   │   ├── deps.py            # Auth dependencies (JWT, user extraction)
│   │   ├── routes/            # 20 route modules
│   │   │   ├── auth.py        # Register, login, /me
│   │   │   ├── profile.py     # Profile CRUD, skills, experience
│   │   │   ├── search.py      # Search trigger, runs, metrics, job actions
│   │   │   ├── applications.py # Application lifecycle, doc generation
│   │   │   ├── telegram.py    # Telegram connection, settings, digest
│   │   │   ├── dashboard.py   # Stats, pipeline, activity
│   │   │   ├── billing.py     # Subscription management
│   │   │   ├── health.py      # Health check, version
│   │   │   └── ...            # ATS, intelligence, outreach, orchestration, tracking
│   │   └── schemas/           # Pydantic v2 request/response models
│   ├── models/                # 14 SQLAlchemy model files (30+ tables)
│   │   ├── user.py            # User, Subscription, AuditLog
│   │   ├── candidate.py       # CandidateProfile, Skills, Experience, Education
│   │   ├── job.py             # Company, Job, JobRequirement
│   │   ├── application.py     # Application, ApplicationEvent, ApplicationDocument
│   │   ├── search_preferences.py
│   │   ├── search_run.py
│   │   ├── user_job_state.py
│   │   ├── user_telegram.py
│   │   └── ...
│   ├── search/                # Personalized search pipeline
│   │   ├── service.py         # PersonalizedSearchService (main orchestrator)
│   │   ├── strategy.py        # SearchStrategy builder with synonym expansion
│   │   ├── base.py            # BaseScraper with retry, rate limiting, UA rotation
│   │   ├── aggregator.py      # Multi-source job aggregation
│   │   ├── remote/            # RemoteOK, Remotive, YC, Wellfound, StartupJobs
│   │   └── bangladesh/        # LinkedIn BD, Facebook Groups, BDTechJobs
│   ├── matching/              # Scoring and ranking
│   │   ├── personalized_scorer.py  # 10-factor weighted scoring
│   │   ├── fit_scorer.py      # JobFitScorer with FitBreakdown
│   │   ├── explainer.py       # "Why This Job?" explanations
│   │   ├── ranker.py          # Weighted ranking formula
│   │   └── deduplicator.py    # Exact + fuzzy dedup, history filtering
│   ├── scheduler/             # Background job scheduling
│   │   ├── personalized_scheduler.py  # APScheduler for daily/every-2-day runs
│   │   └── job_scheduler.py   # Generic job scheduler
│   ├── alerts/                # Notifications
│   │   ├── telegram.py        # TelegramAlerter (per-user messages)
│   │   └── personalized_digest.py  # Digest message builder
│   ├── config.py              # Settings (Pydantic BaseSettings + JSON config)
│   ├── db.py                  # SQLAlchemy engine, sessions, health check
│   ├── auth.py                # JWT token creation/verification
│   └── logging_config.py      # Structured logging setup
├── frontend/                  # Next.js 14 dashboard
│   └── src/
│       ├── app/(dashboard)/   # 13 pages
│       │   ├── profile/       # Profile management
│       │   ├── search-settings/  # Search preferences
│       │   ├── telegram/      # Telegram connection
│       │   ├── saved-jobs/    # Saved jobs grid
│       │   ├── jobs/[id]/     # Job detail with apply/generate
│       │   └── applications/[id]/  # Application workspace
│       ├── components/        # UI components
│       └── lib/api.ts         # API client with 30+ functions
├── alembic/                   # Database migrations
├── config/
│   └── settings.json          # Non-sensitive config (search sources, keywords)
├── docker-compose.yml         # 5 services with security hardening
├── Dockerfile                 # FastAPI multi-stage build
├── Dockerfile.frontend        # Next.js standalone build
├── entrypoint.sh              # Runs Alembic migrations on startup
├── requirements.txt           # Python dependencies (pinned versions)
└── .env.example               # All environment variables documented
```

## Environment Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `DATABASE_URL` | PostgreSQL or SQLite URL | Yes | `sqlite:///data/careeros.db` |
| `JWT_SECRET_KEY` | Secret for JWT tokens | Yes | — |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token expiry | No | `60` |
| `TELEGRAM_ENABLED` | Enable Telegram bot | No | `false` |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token | For bot | — |
| `TELEGRAM_BOT_USERNAME` | Bot username | For bot | — |
| `CORS_ORIGINS` | Allowed CORS origins | No | `http://localhost:3000` |
| `LLM_PROVIDER` | LLM provider | Yes | `ollama` |
| `LLM_MODEL` | Model name | Yes | — |
| `LLM_API_KEY` | API key for LLM | If not local | — |
| `OPENROUTER_API_KEY` | OpenRouter fallback | No | — |
| `OLLAMA_BASE_URL` | Ollama server URL | No | `http://localhost:11434` |
| `LLM_MAX_TOKENS` | Max tokens | No | `2000` |
| `LLM_TEMPERATURE` | Temperature | No | `0.7` |
| `APIFY_TOKEN` | Apify token (YC scraper) | No | — |
| `DB_POOL_SIZE` | PostgreSQL pool size | No | `5` |
| `DB_MAX_OVERFLOW` | Max overflow connections | No | `10` |
| `SMTP_HOST` | Email SMTP host | For email | `smtp.gmail.com` |
| `SMTP_USER` | SMTP username | For email | — |
| `SMTP_PASSWORD` | SMTP password | For email | — |
| `EMAIL_FROM` | Sender email address | For email | — |
| `SENTRY_DSN` | Sentry error tracking | No | — |
| `REDIS_URL` | Redis URL | No | `redis://localhost:6379/0` |
| `ENVIRONMENT` | App environment | No | `development` |
| `LOG_JSON` | JSON log format | No | `false` |
| `LOG_LEVEL` | Log level | No | `INFO` |

## How Personalized Search Works

1. **Build Strategy** — Your profile (skills, roles, location, salary) + preferences (sources, keywords) are compiled into a `SearchStrategy` with synonym expansion
2. **Search Sources** — All enabled sources are queried concurrently with retry, rate limiting, and error isolation
3. **Normalize** — Different field formats (LinkedIn vs Remotive vs YC) are normalized into a consistent schema
4. **Deduplicate** — Exact URL matching + fuzzy title/company similarity (threshold 0.65)
5. **Filter History** — Jobs you've already seen, saved, ignored, or applied to are filtered out
6. **Score** — 10-factor weighted scoring: Role Fit (30%), Skill Fit (25%), Experience Fit (15%), Location (10%), Tech Stack (10%), Company (5%), Salary (5%)
7. **Rank** — Final formula: Match Score (70%) + Freshness (10%) + Novelty (10%) + Preference (10%)
8. **Notify** — Results sent to your Telegram digest and stored in the dashboard
9. **Track** — `SearchRun` records metrics: sources attempted, jobs discovered, matched, recommended

## How Telegram Integration Works

1. **Connect** — Click the deep link in Dashboard → Telegram to associate your chat
2. **Receive Digest** — After each search, receive a personalized message with top matches
3. **Take Action** — Use inline buttons to Save, Ignore, or Prepare Application
4. **Customize** — Toggle notifications, digest frequency, and content in settings

## Development

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=src --cov-report=html

# Lint
flake8 src/ --max-line-length=88

# Format
black src/

# Sort imports
isort src/

# Type checking
mypy src/

# Database migrations
alembic upgrade head
alembic downgrade base
alembic revision --autogenerate -m "description"

# Docker (dev overlay publishes host ports; see docker-compose.dev.yml)
docker-compose build
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d
docker-compose logs -f web
docker-compose down
```

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Backend | FastAPI + SQLAlchemy 2.x + Pydantic v2 |
| Database | SQLite (live Azure F1); PostgreSQL 16 supported by full-platform Docker setup |
| Migrations | Alembic |
| Frontend | Next.js 14 + React 18 + Tailwind CSS |
| Auth | JWT (python-jose) + PBKDF2 password hashing |
| Scheduler | APScheduler |
| Scraping | aiohttp + BeautifulSoup4 |
| Telegram | python-telegram-bot |
| LLM | OpenAI / Anthropic / Ollama / LiteLLM |
| Container | Docker Compose (5 services) |
| Monitoring | Sentry + structured logging |

## License

MIT License
