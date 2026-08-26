"""Notifications module — email, webhooks, and digests."""
from .email_service import EmailService, EmailMessage
from .digest import EmailDigest
from .webhook import WebhookNotifier

__all__ = ["EmailService", "EmailMessage", "EmailDigest", "WebhookNotifier"]
