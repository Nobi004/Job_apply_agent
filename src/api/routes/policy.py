"""Policy routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...db import init_models
from ...models.policy import AgentPolicy
from ..deps import get_db, get_current_user_id, get_current_candidate_id
from ..schemas.policy import PolicyResponse, PolicyUpdate

router = APIRouter(prefix="/policy", tags=["policy"])


@router.get("", response_model=PolicyResponse)
def get_active_policy(
    user_id: int = Depends(get_current_user_id),
    candidate_id: int = Depends(get_current_candidate_id),
    db: Session = Depends(get_db),
):
    """Get the active agent policy for current user."""
    init_models()
    policy = db.query(AgentPolicy).filter(
        AgentPolicy.user_id == user_id,
        AgentPolicy.is_active == True,
    ).first()
    if not policy:
        policy = AgentPolicy(
            user_id=user_id,
            candidate_id=candidate_id,
            name="Default Policy",
        )
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return PolicyResponse.model_validate(policy.__dict__)


@router.patch("", response_model=PolicyResponse)
def update_policy(
    data: PolicyUpdate,
    user_id: int = Depends(get_current_user_id),
    candidate_id: int = Depends(get_current_candidate_id),
    db: Session = Depends(get_db),
):
    """Update the active agent policy for current user."""
    init_models()
    policy = db.query(AgentPolicy).filter(
        AgentPolicy.user_id == user_id,
        AgentPolicy.is_active == True,
    ).first()
    if not policy:
        policy = AgentPolicy(
            user_id=user_id,
            candidate_id=candidate_id,
            name="Default Policy",
        )
        db.add(policy)
        db.flush()

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(policy, field, value)

    db.commit()
    db.refresh(policy)
    return PolicyResponse.model_validate(policy.__dict__)
