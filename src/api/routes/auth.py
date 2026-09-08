"""Authentication routes — register, login, current user."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ...auth import create_access_token, hash_password, verify_password
from ...models.candidate import CandidateProfile
from ...models.user import Subscription, User
from ..deps import get_current_user, get_db
from ..middleware.rate_limiter import RateLimiter
from ..schemas.auth import TokenResponse, UserCreate, UserLogin, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])

# Login attempt tracking — will be initialized with Redis in main.py lifespan
_login_limiter: RateLimiter = RateLimiter(max_requests=5, window_seconds=900)


def init_login_limiter(redis_client=None):
    """Initialize the login rate limiter with Redis backend."""
    global _login_limiter
    _login_limiter = RateLimiter(
        redis_client=redis_client,
        max_requests=5,
        window_seconds=900,
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(data: UserCreate, request: Request, db: Session = Depends(get_db)):
    """Register a new user account."""
    client_ip = request.client.host if request.client else "unknown"
    key = f"login_attempts:{client_ip}"
    is_limited, retry_after = _login_limiter.is_rate_limited(key)
    if is_limited:
        raise HTTPException(
            status_code=429,
            detail=f"Too many login attempts. Try again in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )

    existing = db.query(User).filter((User.email == data.email) | (User.username == data.username)).first()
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

    _login_limiter.record_attempt(key)
    token = create_access_token({"sub": str(user.id), "email": user.email})
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user.__dict__),
        candidate_id=profile.id,  # type: ignore[arg-type]
    )


@router.post("/login", response_model=TokenResponse)
def login(data: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Login with email and password."""
    client_ip = request.client.host if request.client else "unknown"
    key = f"login_attempts:{client_ip}"
    is_limited, retry_after = _login_limiter.is_rate_limited(key)
    if is_limited:
        raise HTTPException(
            status_code=429,
            detail=f"Too many login attempts. Try again in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.query(User).filter(User.email == data.email).first()
    if not user or not verify_password(data.password, user.hashed_password):  # type: ignore[arg-type]
        _login_limiter.record_attempt(key)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")

    _login_limiter.clear(key)
    profile = db.query(CandidateProfile).filter_by(user_id=user.id).first()
    token = create_access_token({"sub": str(user.id), "email": user.email})
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user.__dict__),
        candidate_id=profile.id if profile else None,  # type: ignore[arg-type]
    )


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Get current authenticated user."""
    return UserResponse.model_validate(current_user.__dict__)
