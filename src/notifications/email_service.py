"""Email notification service.

Supports SMTP, SendGrid, and Amazon SES.
"""

from __future__ import annotations

import logging
import smtplib
from dataclasses import dataclass, field
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


@dataclass
class EmailMessage:
    """Email message structure."""

    to: List[str]
    subject: str
    body_text: str = ""
    body_html: str = ""
    from_email: str = ""
    reply_to: str = ""
    cc: List[str] = field(default_factory=list)
    bcc: List[str] = field(default_factory=list)
    attachments: List[Dict[str, Any]] = field(default_factory=list)


class EmailService:
    """Multi-provider email service."""

    def __init__(
        self,
        provider: str = "smtp",
        smtp_host: str = "smtp.gmail.com",
        smtp_port: int = 587,
        smtp_user: str = "",
        smtp_password: str = "",
        from_email: str = "",
        sendgrid_api_key: str = "",
        ses_region: str = "us-east-1",
    ):
        self.provider = provider
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.smtp_user = smtp_user
        self.smtp_password = smtp_password
        self.from_email = from_email
        self.sendgrid_api_key = sendgrid_api_key
        self.ses_region = ses_region

    @classmethod
    def from_config(cls, config: Dict[str, Any]) -> EmailService:
        """Create from app config dict."""
        return cls(
            provider=config.get("email_provider", "smtp"),
            smtp_host=config.get("smtp_host", "smtp.gmail.com"),
            smtp_port=config.get("smtp_port", 587),
            smtp_user=config.get("smtp_user", ""),
            smtp_password=config.get("smtp_password", ""),
            from_email=config.get("email_from", ""),
            sendgrid_api_key=config.get("sendgrid_api_key", ""),
        )

    def send(self, message: EmailMessage) -> Dict[str, Any]:
        """Send an email message.

        Returns:
            {"success": bool, "provider": str, "error": str|None}
        """
        if not message.from_email:
            message.from_email = self.from_email

        try:
            if self.provider == "smtp":
                return self._send_smtp(message)
            elif self.provider == "sendgrid":
                return self._send_sendgrid(message)
            elif self.provider == "ses":
                return self._send_ses(message)
            else:
                return {"success": False, "provider": self.provider, "error": f"Unknown provider: {self.provider}"}
        except Exception as e:
            logger.error("Email send failed via %s: %s", self.provider, e)
            return {"success": False, "provider": self.provider, "error": str(e)}

    def send_notification(self, to: str, subject: str, body: str, html: str = "") -> Dict[str, Any]:
        """Convenience method to send a single notification."""
        msg = EmailMessage(
            to=[to],
            subject=subject,
            body_text=body,
            body_html=html or body,
        )
        return self.send(msg)

    def _send_smtp(self, message: EmailMessage) -> Dict[str, Any]:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = message.subject
        msg["From"] = message.from_email
        msg["To"] = ", ".join(message.to)
        if message.cc:
            msg["Cc"] = ", ".join(message.cc)
        if message.reply_to:
            msg["Reply-To"] = message.reply_to

        if message.body_text:
            msg.attach(MIMEText(message.body_text, "plain"))
        if message.body_html:
            msg.attach(MIMEText(message.body_html, "html"))

        all_recipients = message.to + message.cc + message.bcc

        with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
            server.ehlo()
            if self.smtp_port == 587:
                server.starttls()
            if self.smtp_user and self.smtp_password:
                server.login(self.smtp_user, self.smtp_password)
            server.sendmail(message.from_email, all_recipients, msg.as_string())

        logger.info("Email sent via SMTP to %s", message.to)
        return {"success": True, "provider": "smtp", "error": None}

    def _send_sendgrid(self, message: EmailMessage) -> Dict[str, Any]:
        import requests

        payload: Dict[str, Any] = {
            "personalizations": [{"to": [{"email": t} for t in message.to]}],
            "from": {"email": message.from_email},
            "subject": message.subject,
            "content": [],
        }
        if message.body_text:
            payload["content"].append({"type": "text/plain", "value": message.body_text})
        if message.body_html:
            payload["content"].append({"type": "text/html", "value": message.body_html})

        resp = requests.post(
            "https://api.sendgrid.com/v3/mail/send",
            json=payload,
            headers={
                "Authorization": f"Bearer {self.sendgrid_api_key}",
                "Content-Type": "application/json",
            },
            timeout=30,
        )

        success = resp.status_code in (200, 202)
        return {"success": success, "provider": "sendgrid", "error": None if success else resp.text}

    def _send_ses(self, message: EmailMessage) -> Dict[str, Any]:
        import boto3

        client = boto3.client("ses", region_name=self.ses_region)
        body = message.body_html or message.body_text
        charset = "UTF-8"

        client.send_email(
            Source=message.from_email,
            Destination={"ToAddresses": message.to, "CcAddresses": message.cc},
            Message={
                "Subject": {"Data": message.subject, "Charset": charset},
                "Body": {"Html": {"Data": body, "Charset": charset}},
            },
        )
        logger.info("Email sent via SES to %s", message.to)
        return {"success": True, "provider": "ses", "error": None}
