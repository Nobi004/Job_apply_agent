"""Authentication routes — register, login, sessions, current user."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from ...auth import create_access_token, hash_password, verify_password
from ...auth.tokens import (
    InvalidToken,
    ReuseDetected,
    TokenPair,
    create_token_pair,
    revoke_single_token,
    revoke_token_family,
    rotate_refresh_token,
)
from ...models.candidate import CandidateProfile
from ...models.user import Subscription, User
from ..deps import get_current_user, get_db
from ..middleware.rate_limiter import RateLimiter
from ..schemas.auth import RefreshRequest, TokenResponse, UserCreate, UserLogin, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])

ACCESS_MAX_AGE = 900
REFRESH_MAX_AGE = 604800
REMEMBER_MAX_AGE = 2592000


def _set_session_cookies(response: Response, pair: TokenPair, remember: bool = False) -> None:
    """Set access + refresh cookies (browser sessions)."""
    response.set_cookie(
        "careeros_at",
        pair.access_token,
        max_age=ACCESS_MAX_AGE,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        "careeros_rt",
        pair.refresh_token,
        max_age=REMEMBER_MAX_AGE if remember else REFRESH_MAX_AGE,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )


def _clear_session_cookies(response: Response) -> None:
    """Expire both session cookies (same Path required to clear)."""
    response.delete_cookie("careeros_at", path="/")
    response.delete_cookie("careeros_rt", path="/")


def _token_response(db: Session, user: User, pair: TokenPair) -> TokenResponse:
    """Build the login/refresh response body."""
    profile = db.query(CandidateProfile).filter_by(user_id=user.id).first()
    return TokenResponse(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        user=UserResponse.model_validate(user.__dict__),
        candidate_id=profile.id if profile else None,  # type: ignore[arg-type]
    )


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
def login(
    data: UserLogin,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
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
    pair = create_token_pair(
        db,
        user.id,  # type: ignore[arg-type]
        client_ip,
        request.headers.get("user-agent", ""),
        remember=data.remember,
    )
    _set_session_cookies(response, pair, remember=data.remember)
    return _token_response(db, user, pair)


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    data: RefreshRequest | None = None,
    db: Session = Depends(get_db),
):
    """Rotate a refresh token (cookie preferred, body for API clients)."""
    raw = (data.refresh_token if data else None) or request.cookies.get("careeros_rt")
    if not raw:
        raise HTTPException(status_code=401, detail="Missing refresh token")
    try:
        pair = rotate_refresh_token(
            db, raw, request.client.host if request.client else "unknown", request.headers.get("user-agent", "")
        )
    except ReuseDetected:
        raise HTTPException(status_code=401, detail="Session revoked. Please log in again.")
    except InvalidToken:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    owner_id = _user_id_for_refresh(db, pair)
    if owner_id is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = db.query(User).filter(User.id == owner_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    _set_session_cookies(response, pair)
    return _token_response(db, user, pair)


def _user_id_for_refresh(db: Session, pair: TokenPair) -> int | None:
    """Resolve the owner of a freshly rotated pair (None if vanished)."""
    from ...auth.tokens import _hash
    from ...models.auth_session import RefreshToken

    row = db.query(RefreshToken).filter(RefreshToken.token_hash == _hash(pair.refresh_token)).first()
    if row is None:
        return None
    return row.user_id  # type: ignore[return-value]


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke the current refresh token and clear session cookies."""
    raw = request.cookies.get("careeros_rt")
    if raw:
        revoke_single_token(db, raw)
    _clear_session_cookies(response)
    return {"detail": "Logged out"}


@router.post("/logout-everywhere")
def logout_everywhere(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke all refresh tokens for the user and clear session cookies."""
    revoke_token_family(db, current_user.id)  # type: ignore[arg-type]
    _clear_session_cookies(response)
    return {"detail": "All sessions revoked"}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Get current authenticated user."""
    return UserResponse.model_validate(current_user.__dict__)
