# CareerOS — AI Career Agent Platform

An AI-powered career agent platform that optimizes for interview probability, not application volume. Features ATS scanning, resume optimization, market intelligence, salary negotiation, and automated outreach.

[![CI](https://github.com/Nobi004/Job_apply_agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Nobi004/Job_apply_agent/actions/workflows/ci.yml)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![Tests](https://img.shields.io/badge/tests-738%20passing-brightgreen.svg)]()
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Features

### Core AI Engine
- **LLM Multi-Provider** — OpenAI, Anthropic, Ollama, LiteLLM with automatic fallback
- **ATS Scanner** — Score resumes against job descriptions with keyword matching
- **Resume Optimizer** — Get prioritized suggestions to improve ATS compatibility
- **Skill Gap Analyzer** — Identify missing skills with learning resources
- **Cover Letter Engine** — Generate personalized cover letters

### Market Intelligence
- **Market Analysis** — Aggregate job data for skill demand, salary distributions, remote ratios
- **Salary Negotiation** — AI-generated counter-offer scripts and timing advice
- **Skill Trends** — Track rising/declining/emerging skills over time

### Outreach & Automation
- **Outreach Engine** — Multi-channel personalized cold emails, LinkedIn DMs, follow-ups
- **LinkedIn Automation** — Connection strategy, daily limits, interaction tracking
- **Job Description Parser** — Extract structured data from job postings

### Pipeline & Orchestration
- **Pipeline Orchestrator** — Multi-stage pipelines with pause/resume/retry
- **Event Bus** — Pub/sub for decoupled pipeline events
- **Cron Scheduler** — Recurring job execution with retry logic

### ATS Adapters
- Greenhouse, Lever, Ashby, Workday, SmartRecruiters, iCIMS
- Form auto-fill (Playwright + fallback)

### Production
- **FastAPI** backend with Pydantic v2 schemas
- **Alembic** database migrations
- **Docker** multi-stage builds (FastAPI on port 8000)
- **Sentry** error tracking
- **Prometheus** metrics
- **Rate limiting** and **CSP headers**

## Quick Start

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

# API docs at http://localhost:8000/docs
```

### Docker

```bash
docker-compose up -d
# API at http://localhost:8000
# Docs at http://localhost:8000/docs
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/api/ats/scan` | POST | Scan resume against job description |
| `/api/ats/optimize` | POST | Get resume optimization suggestions |
| `/api/ats/skill-gap` | POST | Analyze skill gaps |
| `/api/intelligence/market/analyze` | POST | Analyze job market data |
| `/api/intelligence/negotiate` | POST | Generate salary negotiation plan |
| `/api/intelligence/trends/analyze` | POST | Analyze skill demand trends |
| `/api/outreach/generate` | POST | Generate personalized outreach |
| `/api/outreach/linkedin/plan` | POST | Plan LinkedIn outreach strategy |
| `/api/orchestration/pipeline/create` | POST | Create pipeline run |
| `/api/orchestration/pipeline/{id}/pause` | POST | Pause pipeline |
| `/api/orchestration/pipeline/{id}/resume` | POST | Resume pipeline |
| `/api/orchestration/events/history` | GET | Get event history |
| `/api/orchestration/cron/jobs` | GET | List scheduled jobs |

## Project Structure

```
Job_apply_agent/
├── src/
│   ├── ai/                    # AI core (LLM, providers, features)
│   │   ├── client.py          # LLM client
│   │   ├── providers/         # OpenAI, Anthropic, Ollama, LiteLLM
│   │   ├── features/          # ATS scanner, optimizer, skill gap, outreach
│   │   └── prompts/           # Prompt templates
│   ├── intelligence/          # Market analysis, salary negotiation, trends
│   ├── automation/            # LinkedIn automation
│   ├── orchestration/         # Pipeline, events, cron
│   ├── api/                   # FastAPI routes + schemas
│   │   ├── main.py            # FastAPI app
│   │   ├── routes/            # API endpoints
│   │   └── schemas/           # Pydantic v2 models
│   ├── models/                # SQLAlchemy ORM models
│   ├── apply/                 # ATS adapters, form filler
│   ├── cache/                 # Redis with in-memory fallback
│   ├── monitoring/            # Sentry + Prometheus
│   └── utils/                 # Circuit breaker, helpers
├── frontend/                  # Next.js frontend (scaffold)
├── alembic/                   # Database migrations
├── tests/                     # 738 tests
├── .github/workflows/         # CI/CD (GitHub Actions)
├── Dockerfile                 # Multi-stage FastAPI build
├── docker-compose.yml         # Docker Compose
└── requirements.txt           # Python dependencies
```

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `LLM_PROVIDER` | LLM provider (openai/anthropic/ollama/litellm) | Yes |
| `LLM_MODEL` | Model name | Yes |
| `OPENAI_API_KEY` | OpenAI API key | If using OpenAI |
| `ANTHROPIC_API_KEY` | Anthropic API key | If using Anthropic |
| `DATABASE_URL` | PostgreSQL/SQLite URL | Yes |
| `REDIS_URL` | Redis URL | No (uses in-memory) |
| `SENTRY_DSN` | Sentry DSN | No |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token | For bot mode |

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

# Run database migrations
alembic upgrade head
```

## License

MIT License
