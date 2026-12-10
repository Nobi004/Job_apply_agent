"""OAuth2 client / grant models for AI connector integrations."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class OAuthClient(Base):
    """Registered third-party connector client (e.g. ChatGPT, Claude)."""

    __tablename__ = "oauth_clients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    redirect_uri: Mapped[str] = mapped_column(Text, nullable=False)
    scopes: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="1")
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, default=datetime.utcnow)

    grants: Mapped[list[OAuthGrant]] = relationship("OAuthGrant", back_populates="client", cascade="all, delete-orphan")


class OAuthGrant(Base):
    """Scoped access / refresh / authorization-code grant for a user+client."""

    __tablename__ = "oauth_grants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    client_id: Mapped[int] = mapped_column(Integer, ForeignKey("oauth_clients.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    scopes: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    # PKCE (RFC 7636): set only on authorization-code grants. The S256
    # challenge is verified against the code_verifier at exchange time.
    code_challenge: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    code_challenge_method: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, default=datetime.utcnow)

    client: Mapped[OAuthClient] = relationship("OAuthClient", back_populates="grants")
