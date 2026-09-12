"""Auth API schemas."""

from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator


class UserCreate(BaseModel):
    """Register new user."""

    email: EmailStr
    username: str
    password: str
    full_name: Optional[str] = ""

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 12:
            raise ValueError("Password must be at least 12 characters")
        if len(v) > 128:
            raise ValueError("Password must be at most 128 characters")
        return v

    @field_validator("username")
    @classmethod
    def username_length(cls, v: str) -> str:
        if len(v) < 3:
            raise ValueError("Username must be at least 3 characters")
        if len(v) > 100:
            raise ValueError("Username must be at most 100 characters")
        return v

    @field_validator("email")
    @classmethod
    def email_max_length(cls, v: str) -> str:
        if len(v) > 255:
            raise ValueError("Email must be at most 255 characters")
        return v


class UserLogin(BaseModel):
    """Login request."""

    email: EmailStr
    password: str
    remember: bool = False


class UserResponse(BaseModel):
    """User response (no password)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str
    full_name: Optional[str] = ""
    is_active: bool = True
    is_admin: bool = False


class TokenResponse(BaseModel):
    """JWT token response."""

    access_token: str
    token_type: str = "bearer"
    refresh_token: Optional[str] = None
    user: UserResponse
    candidate_id: Optional[int] = None


class RefreshRequest(BaseModel):
    """Refresh request (cookie preferred; body for API clients)."""

    refresh_token: Optional[str] = None


class SubscriptionResponse(BaseModel):
    """Subscription response."""

    model_config = ConfigDict(from_attributes=True)

    plan: str
    status: str
    monthly_applications: int
    max_applications_per_month: int
    price_monthly: float
