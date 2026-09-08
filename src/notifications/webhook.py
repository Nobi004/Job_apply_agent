"""Webhook notification service — Slack, Discord, custom."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

import requests

logger = logging.getLogger(__name__)


class WebhookNotifier:
    """Send notifications via webhooks (Slack, Discord, custom)."""

    def __init__(self, webhook_url: str = "", webhook_type: str = "slack"):
        self.webhook_url = webhook_url
        self.webhook_type = webhook_type

    def send(self, message: str, title: str = "", level: str = "info") -> Dict[str, Any]:
        """Send a webhook notification.

        Args:
            message: Notification message text.
            title: Optional title/heading.
            level: info, success, warning, error.

        Returns:
            {"success": bool, "error": str|None}
        """
        if not self.webhook_url:
            return {"success": False, "error": "No webhook URL configured"}

        try:
            if self.webhook_type == "slack":
                return self._send_slack(message, title, level)
            elif self.webhook_type == "discord":
                return self._send_discord(message, title, level)
            else:
                return self._send_generic(message, title, level)
        except Exception as e:
            logger.error("Webhook send failed: %s", e)
            return {"success": False, "error": str(e)}

    def send_new_jobs(self, jobs: List[Dict], count: int = 0) -> Dict[str, Any]:
        """Send notification about new jobs found."""
        if not jobs:
            return {"success": True, "error": None}

        lines = [f"🔍 *{count or len(jobs)} new jobs found*"]
        for job in jobs[:5]:
            title = job.get("title", "Unknown")
            company = job.get("company", "Unknown")
            score = job.get("match_score")
            score_text = f" ({score}/100)" if score else ""
            lines.append(f"• {title} at {company}{score_text}")

        return self.send("\n".join(lines), title="New Jobs", level="info")

    def send_application_update(self, job_title: str, company: str, status: str) -> Dict[str, Any]:
        """Send notification about application status change."""
        emoji = {"applied": "📨", "interview": "🎯", "rejected": "❌", "offer": "🎉"}.get(status, "📋")
        msg = f"{emoji} Application {status}: {job_title} at {company}"
        level = "success" if status in ("interview", "offer") else "info"
        return self.send(msg, title="Application Update", level=level)

    def send_followup_reminder(self, contact: str, company: str, days: int) -> Dict[str, Any]:
        """Send follow-up reminder."""
        msg = f"⏰ Follow-up reminder: {contact} at {company} ({days} days since last contact)"
        return self.send(msg, title="Follow-up Due", level="warning")

    def send_error(self, error_msg: str, context: str = "") -> Dict[str, Any]:
        """Send error notification."""
        msg = f"❌ Error: {error_msg}"
        if context:
            msg += f"\nContext: {context}"
        return self.send(msg, title="Error", level="error")

    def _send_slack(self, message: str, title: str, level: str) -> Dict[str, Any]:
        color = {"info": "#36a64f", "success": "#36a64f", "warning": "#ff9900", "error": "#ff0000"}.get(
            level, "#36a64f"
        )
        payload = {
            "attachments": [
                {
                    "color": color,
                    "title": title or "CareerOS Notification",
                    "text": message,
                    "footer": "CareerOS AI Agent",
                }
            ]
        }
        resp = requests.post(self.webhook_url, json=payload, timeout=10)
        return {"success": resp.status_code == 200, "error": None if resp.status_code == 200 else resp.text}

    def _send_discord(self, message: str, title: str, level: str) -> Dict[str, Any]:
        color = {"info": 0x36A64F, "success": 0x36A64F, "warning": 0xFF9900, "error": 0xFF0000}.get(level, 0x36A64F)
        payload = {
            "embeds": [
                {
                    "title": title or "CareerOS Notification",
                    "description": message,
                    "color": color,
                }
            ]
        }
        resp = requests.post(self.webhook_url, json=payload, timeout=10)
        return {
            "success": resp.status_code in (200, 204),
            "error": None if resp.status_code in (200, 204) else resp.text,
        }

    def _send_generic(self, message: str, title: str, level: str) -> Dict[str, Any]:
        payload = {"title": title, "message": message, "level": level}
        resp = requests.post(self.webhook_url, json=payload, timeout=10)
        return {"success": resp.status_code in (200, 201, 204), "error": None if resp.status_code < 400 else resp.text}
