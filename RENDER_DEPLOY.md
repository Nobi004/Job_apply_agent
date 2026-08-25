# Render Deployment Guide

This guide explains how to deploy the Job Search Agent to Render.

## Prerequisites

1. GitHub account with the repository
2. Render account (free tier available)
3. Telegram bot token and chat ID

## Step 1: Create Render Account

1. Go to [render.com](https://render.com)
2. Sign up with GitHub
3. Verify your email

## Step 2: Create PostgreSQL Database

1. In Render dashboard, click **New** → **PostgreSQL**
2. Name: `job-search-db`
3. Database: `jobsearch`
4. User: `jobsearch`
5. Plan: **Free** (or Starter for production)
6. Click **Create Database**
7. Copy the **Internal Database URL** (you'll need this later)

## Step 3: Create Web Service

1. In Render dashboard, click **New** → **Web Service**
2. Connect your GitHub repository
3. Configure:
   - **Name**: `job-search-agent`
   - **Runtime**: Python
   - **Build Command**: `pip install -r requirements.txt && npm install`
   - **Start Command**: `gunicorn --bind 0.0.0.0:$PORT --workers 4 --timeout 120 src.tracker.dashboard:app`
   - **Plan**: Starter ($7/month)

## Step 4: Set Environment Variables

In the Web Service settings, add these environment variables:

| Key | Value |
|-----|-------|
| `PYTHON_VERSION` | `3.11` |
| `FLASK_SECRET_KEY` | (click "Generate") |
| `DATABASE_URL` | (paste from Step 2) |
| `TELEGRAM_BOT_TOKEN` | (your bot token) |
| `TELEGRAM_CHAT_ID` | (your chat ID) |
| `APIFY_TOKEN` | (your Apify token) |

## Step 5: Deploy

1. Click **Create Web Service**
2. Wait for deployment (usually 2-3 minutes)
3. Your dashboard will be live at `https://job-search-agent.onrender.com`

## Step 6: Create Cron Job (Optional)

For daily automated searches:

1. In Render dashboard, click **New** → **Cron Job**
2. Configure:
   - **Name**: `daily-job-search`
   - **Runtime**: Python
   - **Schedule**: `0 9 * * *` (9 AM daily)
   - **Build Command**: `pip install -r requirements.txt && npm install`
   - **Command**: `python -m src.main --search-only`
3. Add the same environment variables as Step 4
4. Click **Create Cron Job**

## Step 7: Set Up Telegram Bot

1. Open Telegram and search for your bot
2. Send `/start`
3. Send `/search` to test
4. Send `/status` to verify

## Monitoring

### Health Check

```bash
curl https://your-app.onrender.com/health
```

### Logs

In Render dashboard, go to your service → **Logs** tab

### Metrics

In Render dashboard, go to your service → **Metrics** tab

## Troubleshooting

### Common Issues

1. **Build fails**: Check that all dependencies are in `requirements.txt`
2. **Database connection error**: Verify `DATABASE_URL` is correct
3. **Bot not responding**: Check `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`
4. **Resume generation fails**: Ensure Node.js is installed (check Dockerfile)

### Debug Mode

To enable debug logging, add to environment variables:

```
PYTHONUNBUFFERED=1
```

## Cost Estimation

| Service | Plan | Cost |
|---------|------|------|
| Web Service | Starter | $7/month |
| PostgreSQL | Starter | $7/month |
| Cron Job | Free | $0 |
| **Total** | | **$14/month** |

## Upgrading

To upgrade from free tier:

1. Go to service settings
2. Change plan to Starter
3. Confirm upgrade

## Support

For issues, check:
- [Render Documentation](https://render.com/docs)
- [GitHub Issues](https://github.com/Nobi004/Job_apply_agent/issues)
