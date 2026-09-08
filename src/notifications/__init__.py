"""Notifications module — email, webhooks, and digests."""

from .digest import EmailDigest
from .email_service import EmailMessage, EmailService
from .webhook import WebhookNotifier

__all__ = ["EmailService", "EmailMessage", "EmailDigest", "WebhookNotifier"]
