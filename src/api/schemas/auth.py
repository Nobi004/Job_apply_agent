"""Auth API schemas."""
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr


class UserCreate(BaseModel):
    """Register new user."""
    email: str
    username: str
    password: str
    full_name: Optional[str] = ""


class UserLogin(BaseModel):
    """Login request."""
    email: str
    password: str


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
    user: UserResponse


class SubscriptionResponse(BaseModel):
    """Subscription response."""
    model_config = ConfigDict(from_attributes=True)

    plan: str
    status: str
    monthly_applications: int
    max_applications_per_month: int
    price_monthly: float
