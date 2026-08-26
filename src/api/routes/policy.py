"""Policy routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...db import init_models
from ...models.policy import AgentPolicy
from ..deps import get_db
from ..schemas.policy import PolicyResponse, PolicyUpdate

router = APIRouter(prefix="/policy", tags=["policy"])


@router.get("", response_model=PolicyResponse)
def get_active_policy(db: Session = Depends(get_db)):
    """Get the active agent policy."""
    init_models()
    policy = db.query(AgentPolicy).filter(AgentPolicy.is_active == True).first()
    if not policy:
        # Create default policy
        policy = AgentPolicy(candidate_id=1, name="Default Policy")
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return PolicyResponse.model_validate(policy.__dict__)


@router.patch("", response_model=PolicyResponse)
def update_policy(
    data: PolicyUpdate,
    db: Session = Depends(get_db),
):
    """Update the active agent policy."""
    init_models()
    policy = db.query(AgentPolicy).filter(AgentPolicy.is_active == True).first()
    if not policy:
        policy = AgentPolicy(candidate_id=1, name="Default Policy")
        db.add(policy)
        db.flush()

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(policy, field, value)

    db.commit()
    db.refresh(policy)
    return PolicyResponse.model_validate(policy.__dict__)
