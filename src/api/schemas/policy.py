"""Policy API schemas."""
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class PolicyResponse(BaseModel):
    """Agent policy response."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = "Default Policy"
    max_applications_per_day: int = 10
    min_match_score: float = 70
    min_salary: Optional[float] = None
    remote_only: bool = False
    allowed_roles: Optional[str] = None
    excluded_companies: Optional[str] = None
    require_human_approval: bool = True
    auto_apply_if_score: Optional[float] = None
    auto_apply_if_experience_fit: Optional[str] = None
    is_active: bool = True


class PolicyUpdate(BaseModel):
    """Update policy request."""
    name: Optional[str] = None
    max_applications_per_day: Optional[int] = None
    min_match_score: Optional[float] = None
    min_salary: Optional[float] = None
    remote_only: Optional[bool] = None
    allowed_roles: Optional[str] = None
    excluded_companies: Optional[str] = None
    require_human_approval: Optional[bool] = None
    auto_apply_if_score: Optional[float] = None
    auto_apply_if_experience_fit: Optional[str] = None


class PolicyCreate(BaseModel):
    """Create a new policy."""
    name: str = "Default Policy"
    max_applications_per_day: int = 10
    min_match_score: float = 70
    min_salary: Optional[float] = None
    remote_only: bool = False
    allowed_roles: Optional[str] = None
    excluded_companies: Optional[str] = None
    require_human_approval: bool = True
    auto_apply_if_score: Optional[float] = None
    auto_apply_if_experience_fit: Optional[str] = None
