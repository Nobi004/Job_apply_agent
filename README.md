# Job Apply Agent

Automated job search and application system for AI/ML Engineer roles.

## Features

- **Multi-source job search** - RemoteOK, Remotive, YC WAS, Wellfound, LinkedIn BD, Facebook Groups
- **Intelligent matching** - Score and filter jobs based on profile fit (>=70% threshold)
- **Tailored resumes** - Generate unique DOCX + PDF resume per job description
- **Cover letters** - Plain text cover letters in authentic conversational style
- **Auto-apply** - OpenTabs MCP integration for browser automation
- **Telegram alerts** - Real-time notifications for new matches
- **Web dashboard** - Flask dashboard to track all applications

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
playwright install
npm install  # For resume generator
```

### 2. Configure Settings

Edit `config/settings.json` with your API tokens:

```json
{
  "alerts": {
    "telegram": {
      "bot_token": "YOUR_BOT_TOKEN",
      "chat_id": "YOUR_CHAT_ID"
    }
  },
  "apify": {
    "token": "YOUR_APIFY_TOKEN"
  }
}
```

### 3. Run Daily Search

```bash
python scripts/run_daily.py
```

### 4. Run Dashboard

```bash
python -m src.main --dashboard
```

Then open http://localhost:5000

## API Tokens Needed

| Service | Purpose | Setup |
|---------|---------|-------|
| Apify | YC WAS job scraper | https://apify.com |
| Telegram Bot | Notifications | @BotFather in Telegram |
| Facebook | BD groups scraping | Run `scripts/setup_facebook.py` |

## Project Structure

```
Job_apply_agent/
├── resume.generator.js          # JS resume generator (DOCX output)
├── resume.config.infosys.js     # Base resume template
├── config/settings.json         # Configuration
├── src/
│   ├── main.py                  # Entry point
│   ├── search/                  # Job scrapers
│   ├── matching/                # Scoring & dedup
│   ├── apply/                   # Resume & cover letter
│   ├── alerts/                  # Telegram
│   └── tracker/                 # Database & dashboard
├── scripts/                     # Setup & run scripts
└── data/                        # Generated files (gitignored)
```

## Git Workflow

```
main (production)
  └── develop (integration)
        ├── feature/foundation
        ├── feature/search-remote
        ├── feature/search-bangladesh
        ├── feature/matching
        ├── feature/resume-generator
        ├── feature/auto-apply
        ├── feature/telegram
        └── feature/dashboard
```
