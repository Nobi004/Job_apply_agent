"""Authentication routes — register, login, current user."""
import time
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ...models.user import User, Subscription
from ...models.candidate import CandidateProfile
from ...auth import hash_password, verify_password, create_access_token
from ..deps import get_db, get_current_user
from ..schemas.auth import UserCreate, UserLogin, UserResponse, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])

# Login attempt tracking (in-memory, per IP)
_login_attempts: dict = defaultdict(list)
_MAX_ATTEMPTS = 5
_LOCKOUT_SECONDS = 900  # 15 minutes


def _check_rate_limit(ip: str):
    """Check if IP has exceeded login attempt rate limit."""
    now = time.time()
    cutoff = now - _LOCKOUT_SECONDS
    _login_attempts[ip] = [t for t in _login_attempts[ip] if t > cutoff]
    if len(_login_attempts[ip]) >= _MAX_ATTEMPTS:
        remaining = int(_login_attempts[ip][0] + _LOCKOUT_SECONDS - now)
        raise HTTPException(
            status_code=429,
            detail=f"Too many login attempts. Try again in {remaining}s.",
            headers={"Retry-After": str(remaining)},
        )


def _record_attempt(ip: str):
    """Record a login attempt from this IP."""
    _login_attempts[ip].append(time.time())


def _clear_attempts(ip: str):
    """Clear login attempts after successful login."""
    _login_attempts.pop(ip, None)


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(data: UserCreate, request: Request, db: Session = Depends(get_db)):
    """Register a new user account."""
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)

    existing = db.query(User).filter(
        (User.email == data.email) | (User.username == data.username)
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email or username already registered")

    user = User(
        email=data.email,
        username=data.username,
        hashed_password=hash_password(data.password),
        full_name=data.full_name or "",
    )
    db.add(user)
    db.flush()

    sub = Subscription(user_id=user.id, plan="free", max_applications_per_month=20)
    db.add(sub)

    profile = CandidateProfile(
        user_id=user.id,
        name=data.full_name or data.username,
        email=data.email,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)
    db.refresh(profile)

    _record_attempt(client_ip)
    token = create_access_token({"sub": str(user.id), "email": user.email})
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user.__dict__),
        candidate_id=profile.id,
    )


@router.post("/login", response_model=TokenResponse)
def login(data: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Login with email and password."""
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)

    user = db.query(User).filter(User.email == data.email).first()
    if not user or not verify_password(data.password, user.hashed_password):
        _record_attempt(client_ip)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")

    _clear_attempts(client_ip)
    profile = db.query(CandidateProfile).filter_by(user_id=user.id).first()
    token = create_access_token({"sub": str(user.id), "email": user.email})
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user.__dict__),
        candidate_id=profile.id if profile else None,
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Get current authenticated user."""
    return UserResponse.model_validate(current_user.__dict__)
