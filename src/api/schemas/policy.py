"""Policy API schemas."""
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class PolicyResponse(BaseModel):
    """Agent policy response."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    max_applications_per_day: int = 20
    min_match_score: float = 70
    min_salary: Optional[float] = None
    remote_only: bool = True
    allowed_roles: Optional[str] = None
    excluded_companies: Optional[str] = None
    require_human_approval: bool = True
    is_active: bool = True


class PolicyUpdate(BaseModel):
    """Update policy request."""
    max_applications_per_day: Optional[int] = None
    min_match_score: Optional[float] = None
    min_salary: Optional[float] = None
    remote_only: Optional[bool] = None
    allowed_roles: Optional[str] = None
    excluded_companies: Optional[str] = None
    require_human_approval: Optional[bool] = None
