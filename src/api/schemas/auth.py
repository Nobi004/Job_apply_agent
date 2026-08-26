"""Auth API schemas."""
from typing import Optional

from pydantic import BaseModel, EmailStr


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
    id: int
    email: str
    username: str
    full_name: Optional[str] = ""
    is_active: bool = True
    is_admin: bool = False

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class SubscriptionResponse(BaseModel):
    """Subscription response."""
    plan: str
    status: str
    monthly_applications: int
    max_applications_per_month: int
    price_monthly: float

    class Config:
        from_attributes = True
