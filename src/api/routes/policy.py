"""Policy routes — full CRUD for agent policies."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ...models.policy import AgentPolicy
from ..deps import get_current_candidate_id, get_current_user_id, get_db
from ..schemas.policy import PolicyCreate, PolicyResponse, PolicyUpdate

router = APIRouter(prefix="/policy", tags=["policy"])


@router.get("", response_model=PolicyResponse)
def get_active_policy(
    user_id: int = Depends(get_current_user_id),
    candidate_id: int = Depends(get_current_candidate_id),
    db: Session = Depends(get_db),
):
    """Get the active agent policy for current user."""
    policy = (
        db.query(AgentPolicy)
        .filter(
            AgentPolicy.user_id == user_id,
            AgentPolicy.is_active == True,  # noqa: E712
        )
        .first()
    )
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


@router.get("/all", response_model=List[PolicyResponse])
def list_policies(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """List all policies for current user."""
    policies = (
        db.query(AgentPolicy)
        .filter(
            AgentPolicy.user_id == user_id,
        )
        .order_by(AgentPolicy.created_at.desc())
        .all()
    )
    return [PolicyResponse.model_validate(p.__dict__) for p in policies]


@router.post("", response_model=PolicyResponse, status_code=201)
def create_policy(
    data: PolicyCreate,
    user_id: int = Depends(get_current_user_id),
    candidate_id: int = Depends(get_current_candidate_id),
    db: Session = Depends(get_db),
):
    """Create a new policy (deactivates previous active policy)."""
    # Deactivate current active policy
    old_active = (
        db.query(AgentPolicy)
        .filter(
            AgentPolicy.user_id == user_id,
            AgentPolicy.is_active == True,  # noqa: E712
        )
        .first()
    )
    if old_active:
        old_active.is_active = False  # type: ignore[assignment]

    policy = AgentPolicy(
        user_id=user_id,
        candidate_id=candidate_id,
        **data.model_dump(),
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
    policy = (
        db.query(AgentPolicy)
        .filter(
            AgentPolicy.user_id == user_id,
            AgentPolicy.is_active == True,  # noqa: E712
        )
        .first()
    )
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


@router.delete("", status_code=204)
def deactivate_policy(
    user_id: int = Depends(get_current_user_id),
    db: Session = Depends(get_db),
):
    """Deactivate (soft-delete) the current active policy."""
    policy = (
        db.query(AgentPolicy)
        .filter(
            AgentPolicy.user_id == user_id,
            AgentPolicy.is_active == True,  # noqa: E712
        )
        .first()
    )
    if not policy:
        raise HTTPException(status_code=404, detail="No active policy found")

    policy.is_active = False  # type: ignore[assignment]
    db.commit()
