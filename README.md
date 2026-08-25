# Job Apply Agent

An automated AI/ML job search and application system with Telegram control, web dashboard, and cloud deployment.

[![CI](https://github.com/Nobi004/Job_apply_agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Nobi004/Job_apply_agent/actions/workflows/ci.yml)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Features

- **Multi-source job search** - Remotive, LinkedIn, YC WAS, Wellfound, Facebook Groups
- **Intelligent matching** - AI-powered scoring based on your profile
- **Tailored resumes** - Generate unique DOCX + PDF resume per job
- **Cover letters** - Plain text cover letters in authentic style
- **Telegram control** - Search, apply, and track from Telegram
- **Web dashboard** - Visual interface to manage applications
- **Cloud deployment** - Docker + Render hosting
- **CI/CD pipeline** - Automated testing and deployment

## Quick Start

### Local Development

```bash
# Clone repository
git clone https://github.com/Nobi004/Job_apply_agent.git
cd Job_apply_agent

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt
playwright install
npm install

# Copy environment file
cp .env.example .env

# Edit .env with your tokens
# Then run
python -m src.main --dashboard
```

### Docker

```bash
# Build and run
docker-compose up -d

# Or build manually
docker build -t job-search-agent .
docker run -p 5000:5000 job-search-agent
```

### Render Deployment

1. Push to GitHub
2. Create Render account at render.com
3. Create PostgreSQL database
4. Create Web Service from GitHub repo
5. Set environment variables
6. Deploy

See [RENDER_DEPLOY.md](RENDER_DEPLOY.md) for detailed instructions.

## Telegram Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message with menu |
| `/search` | Run job search now |
| `/status` | Show search statistics |
| `/jobs` | List your matched jobs |
| `/apply <id>` | Get job details for applying |
| `/applied <id>` | Mark job as applied |
| `/resume <id>` | Generate resume for a job |
| `/dashboard` | Open web dashboard |
| `/help` | Show all commands |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/api/jobs` | GET | Get all jobs |
| `/api/stats` | GET | Get statistics |
| `/api/job/<id>` | GET | Get job details |
| `/api/job/<id>/apply` | POST | Mark as applied |
| `/api/job/<id>/prefill` | POST | Get pre-fill data |
| `/api/job/<id>/copy-text` | GET | Get copy-paste text |

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `FLASK_SECRET_KEY` | Flask secret key | Yes |
| `DATABASE_URL` | PostgreSQL connection URL | Yes (Render) |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token | Yes |
| `TELEGRAM_CHAT_ID` | Telegram chat ID | Yes |
| `APIFY_TOKEN` | Apify API token | Yes |
| `SENTRY_DSN` | Sentry DSN for error tracking | No |

## Project Structure

```
Job_apply_agent/
├── src/
│   ├── main.py                 # Entry point
│   ├── telegram_bot.py         # Telegram bot
│   ├── config.py               # Configuration
│   ├── search/                 # Job scrapers
│   ├── matching/               # Scoring & dedup
│   ├── apply/                  # Resume & cover letter
│   ├── alerts/                 # Telegram alerts
│   ├── tracker/                # Database & dashboard
│   └── utils/                  # Helper functions
├── tests/                      # Unit tests
├── templates/                  # HTML templates
├── config/                     # Configuration files
├── scripts/                    # Setup & run scripts
├── data/                       # Generated files
├── .github/workflows/          # CI/CD
├── Dockerfile                  # Docker config
├── docker-compose.yml          # Docker Compose
├── render.yaml                 # Render config
└── requirements.txt            # Python dependencies
```

## Git Workflow

```
main (production)
  ├── develop (integration)
  │     ├── feature/telegram-bot
  │     ├── feature/postgresql
  │     ├── feature/render-deploy
  │     └── feature/testing
  ├── release/v1.0.0
  └── hotfix/critical-bug
```

## Development

### Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=src --cov-report=html

# Run specific test
pytest tests/test_matching.py -v
```

### Code Quality

```bash
# Format code
black src/

# Sort imports
isort src/

# Lint
flake8 src/

# Type check
mypy src/

# Run all checks
pre-commit run --all-files
```

### Manual Testing

```bash
# Run daily search
python -m src.main --search-only

# Run dashboard
python -m src.main --dashboard

# Run Telegram bot
python -m src.main --bot

# Run all
python -m src.main --all
```

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Support

- [GitHub Issues](https://github.com/Nobi004/Job_apply_agent/issues)
- [Email](mailto:mdmnb435@gmail.com)
