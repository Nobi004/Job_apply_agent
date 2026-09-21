# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Resume library: upload (PDF/DOCX/TXT), multi-resume list, primary flag, parsed preview, confirm-import merge into profile (resumes)
- ATS check for any resume × job pair with score backfill, per-application source-resume attach and best-resume recommender (resumes)
- Google OIDC login with verified-email auto-link and takeover guard (PR-3)
- Frontend verification, password-reset, and OAuth callback flows (PR-3)
- Refresh-reuse security alerts (PR-3)
- Email OTP verification with attempt caps and resend cooldowns (PR-2)
- OTP password reset with session invalidation (PR-2)
- Account lockout, audit trail, breach-password screening (PR-2)
- Auth sessions: rotating refresh tokens with reuse detection (PR-1)
- Cookie + Bearer dual transport, token versioning, verified gate (PR-1)
- Session endpoints: login pairs, refresh, logout, logout-everywhere (PR-1)
- Telegram bot for remote control
- PostgreSQL database support
- Docker containerization
- Render deployment configuration
- GitHub Actions CI/CD
- Pre-commit hooks for code quality
- Unit tests for all modules

### Changed
- Database schema for PostgreSQL compatibility
- Resume generation now supports config parameter
- Scoring algorithm improved with broader keyword matching

### Fixed
- Dashboard template path resolution
- PDF conversion timeout issue
- LinkedIn scraper now fetches full job descriptions

## [0.1.0] - 2026-08-26

### Added
- Initial project structure
- Job search from multiple sources (Remotive, LinkedIn, YC WAS)
- Job matching and scoring system
- Resume generator (JavaScript)
- Cover letter generator
- Flask dashboard with dark theme
- Telegram notifications
- SQLite database for tracking
- Facebook groups scraper (basic)
- Daily run script

### Known Issues
- Facebook scraper times out due to headless browser detection
- Wellfound/StartupJobs scrapers return 0 jobs (need API keys)
