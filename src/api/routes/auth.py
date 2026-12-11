"""Authentication routes — register, login, sessions, verification, current user."""

import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

import requests
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from ...auth import hash_password, verify_password
from ...auth.otp import CooldownActive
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
from ...models.job import Job
from ...models.search_preferences import SearchPreferences
from ...models.user import AuditLog, Subscription, User
from ..deps import get_current_user, get_db
from ..middleware.rate_limiter import RateLimiter
from ..schemas.auth import RefreshRequest, TokenResponse, UserCreate, UserLogin, UserResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15

ACCESS_MAX_AGE = 3600
REFRESH_MAX_AGE = 604800
REMEMBER_MAX_AGE = 2592000


def _cookie_secure() -> bool:
    # Secure cookies break http://localhost dev (never sent) — only enforce in prod.
    return os.getenv("ENVIRONMENT", "development") == "production"


def _set_session_cookies(response: Response, pair: TokenPair, remember: bool = False) -> None:
    """Set access + refresh cookies (browser sessions)."""
    secure = _cookie_secure()
    response.set_cookie(
        "careeros_at",
        pair.access_token,
        max_age=ACCESS_MAX_AGE,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        "careeros_rt",
        pair.refresh_token,
        max_age=REMEMBER_MAX_AGE if remember else REFRESH_MAX_AGE,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )


def _clear_session_cookies(response: Response) -> None:
    """Expire both session cookies (same attrs required to clear)."""
    secure = _cookie_secure()
    response.delete_cookie("careeros_at", path="/", secure=secure, samesite="lax")
    response.delete_cookie("careeros_rt", path="/", secure=secure, samesite="lax")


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


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _audit(db: Session, user_id, action: str, ip: str) -> None:
    """Write an auth audit row (caller commits; safe to call before raises)."""
    db.add(AuditLog(user_id=user_id, action=action, resource="auth", ip_address=ip))


def _send_auth_email(to_email: str, subject: str, body: str) -> None:
    """Best-effort auth email. Never breaks the request path when unconfigured."""
    try:
        from ...notifications.email_service import EmailMessage, EmailService

        svc = EmailService(
            smtp_host=os.getenv("SMTP_HOST", "smtp.gmail.com"),
            smtp_port=int(os.getenv("SMTP_PORT", "587")),
            smtp_user=os.getenv("SMTP_USER", ""),
            smtp_password=os.getenv("SMTP_PASSWORD", ""),
            from_email=os.getenv("EMAIL_FROM", ""),
        )
        if not svc.smtp_user:
            logger.info("SMTP not configured; skipping auth email to %s", to_email)
            return
        svc.send(EmailMessage(to=[to_email], subject=subject, body_text=body))
    except Exception:
        logger.exception("auth email failed")


def _send_reuse_alert(db: Session, raw_token: str) -> None:
    """Email the owner when a rotated refresh token is replayed."""
    from ...auth.tokens import _hash
    from ...models.auth_session import RefreshToken

    row = db.query(RefreshToken).filter(RefreshToken.token_hash == _hash(raw_token)).first()
    if row is None:
        return
    user = db.query(User).filter(User.id == row.user_id).first()
    if user is None:
        return
    _send_auth_email(
        user.email,  # type: ignore[arg-type]
        "CareerOS: new sign-in detected",
        "A used session token was presented again. All sessions were revoked as a precaution. "
        "If this was not you, reset your password immediately.",
    )


def _lockout_remaining(user: User) -> int:
    """Seconds until lockout expires (0 if not locked)."""
    if user.locked_until is None:
        return 0
    locked_until = user.locked_until
    if locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=timezone.utc)
    return max(0, int((locked_until - _now()).total_seconds()))


def _is_password_breached(password: str) -> bool:
    """HaveIBeenPwned k-anonymity check. Fail-open on any error.

    Skipped entirely when ENVIRONMENT=test so the suite stays hermetic;
    production always checks.
    """
    if os.getenv("ENVIRONMENT") == "test":
        return False
    try:
        import hashlib as _hashlib

        digest = _hashlib.sha1(password.encode(), usedforsecurity=False).hexdigest().upper()
        resp = requests.get(f"https://api.pwnedpasswords.com/range/{digest[:5]}", timeout=2)
        if resp.status_code != 200:
            return False
        return any(line.split(":")[0].strip() == digest[5:] for line in resp.text.splitlines() if line.strip())
    except Exception:
        return False


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(data: UserCreate, request: Request, response: Response, db: Session = Depends(get_db)):
    """Register a new user account (sets session cookies + issues verify OTP)."""
    client_ip = request.client.host if request.client else "unknown"
    key = f"login_attempts:{client_ip}"
    is_limited, retry_after = _login_limiter.would_limit(key)
    if is_limited:
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    existing = db.query(User).filter((User.email == data.email) | (User.username == data.username)).first()
    if existing:
        # Generic conflict to reduce enumeration (same status, no field hint).
        raise HTTPException(status_code=409, detail="Account already registered")
    if _is_password_breached(data.password):
        raise HTTPException(
            status_code=400,
            detail="This password has appeared in breaches. Choose a different one.",
        )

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
    db.flush()

    # Issue verification OTP BEFORE commit so SMTP fail-open doesn't strand user
    # without a code. If email unconfigured, log code for dev and continue.
    try:
        from ...auth.otp import issue_otp as _issue

        code = _issue(db, user.id, "verify")  # type: ignore[arg-type]
    except Exception:
        logger.exception("OTP issue failed on register")
        code = None
    try:
        if code:
            _send_auth_email(
                user.email,  # type: ignore[arg-type]
                "CareerOS: verify your email",
                f"Your verification code is: {code}. It expires in 10 minutes.",
            )
    except Exception:
        logger.exception("register email failed (OTP already committed)")

    db.commit()
    db.refresh(user)
    db.refresh(profile)

    pair = create_token_pair(
        db,
        user.id,  # type: ignore[arg-type]
        client_ip,
        request.headers.get("user-agent", ""),
        remember=False,
    )
    _set_session_cookies(response, pair, remember=False)
    _audit(db, user.id, "auth.register", request.client.host if request.client else "unknown")
    db.commit()
    return _token_response(db, user, pair)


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

    user = db.query(User).filter(User.email == data.email).first()
    # Account lockout is checked before the IP limiter: it is the more
    # specific signal, and the limiter stays as backstop for spray attacks.
    if user is not None and _lockout_remaining(user) > 0:
        retry_after = _lockout_remaining(user)
        _audit(db, user.id, "auth.locked_attempt", client_ip)
        db.commit()
        raise HTTPException(
            status_code=423,
            detail=f"Account locked. Try again in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )
    # would_limit (not is_rate_limited): attempts are recorded explicitly
    # below, so a counting check would double-count and halve the limit.
    is_limited, retry_after = _login_limiter.would_limit(key)
    if is_limited:
        raise HTTPException(
            status_code=429,
            detail=f"Too many login attempts. Try again in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )
    if not user or not verify_password(data.password, user.hashed_password):  # type: ignore[arg-type]
        _login_limiter.record_attempt(key)
        if user is not None:
            # get_db rolls back on raise, so persist counters explicitly.
            user.failed_login_count = (user.failed_login_count or 0) + 1  # type: ignore[assignment]
            if user.failed_login_count >= MAX_FAILED_LOGINS:
                user.locked_until = _now() + timedelta(minutes=LOCKOUT_MINUTES)  # type: ignore[assignment]
                _send_auth_email(
                    user.email,  # type: ignore[arg-type]
                    "CareerOS: account locked",
                    "Too many failed sign-in attempts. Try again in 15 minutes.",
                )
            _audit(db, user.id, "auth.login_failed", client_ip)
            db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")
    if not user.email_verified_at:
        raise HTTPException(
            status_code=403,
            detail={"message": "Email not verified", "resend": True},
        )

    # Upgrade legacy PBKDF2 hashes to bcrypt on successful login.
    try:
        hp = user.hashed_password or ""
        if "$" in hp and not hp.startswith("$2"):
            user.hashed_password = hash_password(data.password)  # type: ignore[assignment]
    except Exception:
        pass

    _login_limiter.clear(key)
    user.failed_login_count = 0  # type: ignore[assignment]
    user.locked_until = None  # type: ignore[assignment]
    _audit(db, user.id, "auth.login", client_ip)
    pair = create_token_pair(
        db,
        user.id,  # type: ignore[arg-type]
        client_ip,
        request.headers.get("user-agent", ""),
        remember=data.remember,
    )
    _set_session_cookies(response, pair, remember=data.remember)
    return _token_response(db, user, pair)


# Judge demo account: one shared, writable account with sample data, opened
# only through POST /auth/demo-login. Its password is random and never shown,
# so password login cannot reach it. Enable with DEMO_LOGIN_ENABLED=true.
DEMO_JUDGE_EMAIL = "judge.demo@example.com"
DEMO_JUDGE_NAME = "Judge Demo"


# Sample jobs with a full fit breakdown, so the job page shows real bars.
# Keys match the Job model's fit columns; values are fictional.
_DEMO_JOBS = (
    ("Python Backend Developer", 85, {"role_fit": 88, "skill_fit": 86, "experience_fit": 80, "seniority_fit": 82,
                                      "location_fit": 90, "compensation_fit": 70, "domain_fit": 75,
                                      "company_fit": 72, "sponsorship_fit": 60, "career_growth": 78}),
    ("Frontend Developer", 80, {"role_fit": 82, "skill_fit": 78, "experience_fit": 76, "seniority_fit": 80,
                                "location_fit": 90, "compensation_fit": 68, "domain_fit": 70,
                                "company_fit": 74, "sponsorship_fit": 60, "career_growth": 72}),
    ("Data Analyst", 75, {"role_fit": 74, "skill_fit": 72, "experience_fit": 70, "seniority_fit": 76,
                          "location_fit": 90, "compensation_fit": 66, "domain_fit": 68,
                          "company_fit": 70, "sponsorship_fit": 60, "career_growth": 68}),
)


def _ensure_demo_search_keywords(db: Session, user_id: int) -> None:
    """Give the judge account search keywords so Search Now returns matches out of the box."""
    prefs = db.query(SearchPreferences).filter_by(user_id=user_id).first()
    if prefs is None:
        db.add(SearchPreferences(user_id=user_id, keywords="python, fastapi, backend", frequency="manual",
                                 min_match_score=0.0))
    elif not (prefs.keywords or "").strip():
        prefs.keywords = "python, fastapi, backend"  # type: ignore[assignment]


def _ensure_demo_judge(db: Session) -> User:
    user = db.query(User).filter(User.email == DEMO_JUDGE_EMAIL).first()
    if user is not None:
        # Backfill: earlier demo rows were seeded without sub-scores (all 0).
        for title, total, fits in _DEMO_JOBS:
            job = db.query(Job).filter_by(user_id=user.id, title=title).first()
            if job is not None and not job.role_fit and not job.skill_fit:
                for field, value in fits.items():
                    setattr(job, field, float(value))
                job.total_score = float(total)  # type: ignore[assignment]
        _ensure_demo_search_keywords(db, user.id)
        db.commit()
        return user
    user = User(
        email=DEMO_JUDGE_EMAIL,
        username="judge-demo",
        full_name=DEMO_JUDGE_NAME,
        hashed_password=hash_password(secrets.token_urlsafe(32)),
        email_verified_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    db.add(Subscription(user_id=user.id, plan="free"))
    db.add(CandidateProfile(user_id=user.id, name=DEMO_JUDGE_NAME, email=user.email))
    for index, (title, total, fits) in enumerate(_DEMO_JOBS):
        db.add(
            Job(
                user_id=user.id,
                title=title,
                company_name="Example Company (fictional)",
                source="demo",
                location="Remote",
                remote=True,
                url=f"https://example.com/demo-job-{index}",
                description="Fictional sample listing for exploring the CareerOS interface.",
                tags="Python,SQL,React",
                employment_type="full-time",
                total_score=float(total),
                **{field: float(value) for field, value in fits.items()},
            )
        )
    _ensure_demo_search_keywords(db, user.id)
    db.commit()
    return user


@router.post("/demo-login", response_model=TokenResponse)
def demo_login(request: Request, response: Response, db: Session = Depends(get_db)):
    """Sign in as the judge demo account. Returns 404 unless DEMO_LOGIN_ENABLED=true."""
    if os.getenv("DEMO_LOGIN_ENABLED", "").strip().lower() != "true":
        raise HTTPException(status_code=404, detail="Not found")
    client_ip = request.client.host if request.client else "unknown"
    user = _ensure_demo_judge(db)
    _audit(db, user.id, "auth.demo_login", client_ip)  # type: ignore[arg-type]
    pair = create_token_pair(
        db,
        user.id,  # type: ignore[arg-type]
        client_ip,
        request.headers.get("user-agent", ""),
        remember=False,
    )
    _set_session_cookies(response, pair, remember=False)
    db.commit()
    return _token_response(db, user, pair)


class VerifyRequest(BaseModel):
    """Email verification request."""

    code: str


@router.post("/verify")
def verify_email(
    data: VerifyRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Verify email with the OTP code."""
    from ...auth.otp import TooManyAttempts as OTPAttempts
    from ...auth.otp import verify_otp as verify_otp_code

    client_ip = request.client.host if request.client else "unknown"
    try:
        ok = verify_otp_code(db, current_user.id, "verify", data.code.strip())  # type: ignore[arg-type]
    except OTPAttempts:
        raise HTTPException(
            status_code=429,
            detail="Too many attempts. Request a new code.",
            headers={"Retry-After": "60"},
        )
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid or expired code")
    current_user.email_verified_at = _now()  # type: ignore[assignment]
    _audit(db, current_user.id, "auth.verified", client_ip)
    db.commit()
    return {"detail": "Email verified"}


@router.post("/resend")
def resend_code(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Issue a fresh verification OTP (resend)."""
    from ...auth.otp import issue_otp as issue_otp_code

    client_ip = request.client.host if request.client else "unknown"
    try:
        code = issue_otp_code(db, current_user.id, "verify")  # type: ignore[arg-type]
    except CooldownActive:
        raise HTTPException(
            status_code=429,
            detail="Code sent too recently. Wait before retrying.",
            headers={"Retry-After": "60"},
        )
    _send_auth_email(
        current_user.email,  # type: ignore[arg-type]
        "CareerOS: verify your email",
        f"Your verification code is: {code}. It expires in 10 minutes.",
    )
    _audit(db, current_user.id, "auth.otp_resent", client_ip)
    db.commit()
    return {"detail": "Verification code sent"}


class ForgotRequest(BaseModel):
    """Password-reset request (email only, always generic response)."""

    email: EmailStr


class ResetRequest(BaseModel):
    """Password reset with OTP code."""

    email: EmailStr
    code: str
    new_password: str = Field(min_length=12, max_length=128)


@router.post("/forgot")
def forgot_password(data: ForgotRequest, request: Request, db: Session = Depends(get_db)):
    """Request a password-reset OTP. Generic response defeats enumeration."""
    from ...auth.otp import issue_otp as issue_otp_code

    client_ip = request.client.host if request.client else "unknown"
    key = f"login_attempts:{client_ip}"
    if _login_limiter.would_limit(key)[0]:
        return {"detail": "If an account exists, a reset code was sent"}
    user = db.query(User).filter(User.email == data.email).first()
    if user is not None:
        try:
            code = issue_otp_code(db, user.id, "reset")  # type: ignore[arg-type]
            _send_auth_email(
                user.email,  # type: ignore[arg-type]
                "CareerOS: password reset code",
                f"Your reset code is: {code}. It expires in 10 minutes.",
            )
            _audit(db, user.id, "auth.reset_requested", client_ip)
            db.commit()
        except CooldownActive:
            pass
    return {"detail": "If an account exists, a reset code was sent"}


@router.post("/reset")
def reset_password(data: ResetRequest, request: Request, db: Session = Depends(get_db)):
    """Reset password with an OTP code (single-use via consumption)."""
    from ...auth.otp import TooManyAttempts as OTPAttempts
    from ...auth.otp import verify_otp as verify_otp_code

    client_ip = request.client.host if request.client else "unknown"
    user = db.query(User).filter(User.email == data.email).first()
    if user is None:
        raise HTTPException(status_code=400, detail="Invalid or expired code")
    try:
        ok = verify_otp_code(db, user.id, "reset", data.code.strip())  # type: ignore[arg-type]
    except OTPAttempts:
        raise HTTPException(
            status_code=429,
            detail="Too many attempts. Request a new code.",
            headers={"Retry-After": "60"},
        )
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid or expired code")
    if _is_password_breached(data.new_password):
        raise HTTPException(
            status_code=400,
            detail="This password has appeared in breaches. Choose a different one.",
        )
    user.hashed_password = hash_password(data.new_password)  # type: ignore[assignment]
    user.password_changed_at = _now()  # type: ignore[assignment]
    user.failed_login_count = 0  # type: ignore[assignment]
    user.locked_until = None  # type: ignore[assignment]
    revoke_token_family(db, user.id)  # type: ignore[arg-type]
    _audit(db, user.id, "auth.password_reset", client_ip)
    db.commit()
    return {"detail": "Password reset. Please log in again."}


@router.get("/google/login")
def google_login(request: Request):
    """Start Google OIDC login (redirects to Google)."""
    import os

    from fastapi.responses import RedirectResponse

    from ...auth.oauth_google import _code_challenge, build_authorize_url, create_state_token

    client_id = os.getenv("GOOGLE_CLIENT_ID", "")
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "")
    if not client_id or not redirect_uri:
        raise HTTPException(status_code=501, detail="Google login is not configured")
    state, nonce, verifier = create_state_token()
    url = build_authorize_url(client_id, redirect_uri, state, nonce, _code_challenge(verifier))
    redirect = RedirectResponse(url=url, status_code=302)
    redirect.set_cookie(
        "careeros_oauth_state", state, max_age=600, httponly=True,
        secure=_cookie_secure(), samesite="lax", path="/",
    )
    return redirect


@router.get("/google/callback")
def google_callback(request: Request, response: Response, db: Session = Depends(get_db)):
    """Google OIDC callback: verify, link-or-create, set session, redirect."""
    import os
    import secrets

    from fastapi.responses import RedirectResponse

    from ...auth import decode_access_token
    from ...auth.oauth_google import OAuthError, exchange_code, verify_id_token

    client_ip = request.client.host if request.client else "unknown"
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
    params = request.query_params
    state, code = params.get("state", ""), params.get("code", "")
    browser_state = request.cookies.get("careeros_oauth_state", "")
    if not state or not browser_state or not secrets.compare_digest(state, browser_state):
        raise HTTPException(status_code=400, detail="Invalid OAuth state")
    state_payload = decode_access_token(state) if state else None
    if (
        not state_payload
        or state_payload.get("purpose") != "oauth_state"
        or not code
        or "nonce" not in state_payload
        or "cv" not in state_payload
    ):
        raise HTTPException(status_code=400, detail="Invalid OAuth state")
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "")
    try:
        tokens = exchange_code(code, redirect_uri, state_payload["cv"])
    except OAuthError as e:
        logger.warning("google code exchange failed: %s", e)
        raise HTTPException(status_code=400, detail="Google authentication failed at token exchange.")
    try:
        profile = verify_id_token(tokens["id_token"], state_payload["nonce"], tokens.get("access_token"))
    except (OAuthError, KeyError) as e:
        logger.warning("google ID token invalid: %s", e)
        raise HTTPException(status_code=400, detail="Google authentication failed at verification.")

    user = db.query(User).filter(User.email == profile.email).first()
    if user is None:
        if not profile.email_verified:
            raise HTTPException(status_code=403, detail="Google email is not verified")
        user = User(
            email=profile.email,
            username=profile.email.split("@")[0] + secrets.token_hex(3),
            hashed_password=hash_password(secrets.token_hex(32)),
            full_name=profile.name,
            email_verified_at=_now(),
            google_sub=profile.sub,
        )
        db.add(user)
        db.flush()
        db.add(Subscription(user_id=user.id, plan="free", max_applications_per_month=20))
        db.add(CandidateProfile(user_id=user.id, name=profile.name or profile.email, email=profile.email))
        _audit(db, user.id, "auth.google_signup", client_ip)
    elif user.google_sub and user.google_sub != profile.sub:
        raise HTTPException(status_code=403, detail="Google account mismatch")
    elif not user.google_sub:
        # Link only when Google attests the email; otherwise an attacker
        # could claim any address with an unverified Google account.
        if not profile.email_verified:
            raise HTTPException(status_code=403, detail="Google email is not verified")
        user.google_sub = profile.sub  # type: ignore[assignment]
        if not user.email_verified_at:
            user.email_verified_at = _now()  # type: ignore[assignment]
        _audit(db, user.id, "auth.google_link", client_ip)
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")
    pair = create_token_pair(
        db,
        user.id,  # type: ignore[arg-type]
        client_ip,
        request.headers.get("user-agent", ""),
    )
    _set_session_cookies(response, pair)
    _audit(db, user.id, "auth.google_login", client_ip)
    db.commit()
    redirect = RedirectResponse(url=f"{frontend_url}/", status_code=302)
    redirect.delete_cookie("careeros_oauth_state", path="/", secure=_cookie_secure(), httponly=True, samesite="lax")
    for value in response.headers.getlist("set-cookie"):
        redirect.headers.append("set-cookie", value)
    return redirect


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
        _send_reuse_alert(db, raw)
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
    """Revoke the current refresh token + denylist access JTI, clear cookies."""
    from ...auth import decode_access_token, revoke_access_token

    raw = request.cookies.get("careeros_rt")
    if raw:
        revoke_single_token(db, raw)
    # Denylist current access token so it can't survive logout to exp.
    authz = request.headers.get("authorization")
    token = None
    if authz and authz.startswith("Bearer "):
        token = authz.replace("Bearer ", "")
    else:
        token = request.cookies.get("careeros_at")
    if token:
        payload = decode_access_token(token)
        # decode returns None if already revoked/invalid — still clear cookies
        if payload and payload.get("jti") and payload.get("exp"):
            try:
                import time

                exp = payload["exp"]
                exp_ts = exp.timestamp() if hasattr(exp, "timestamp") else float(exp)
                if exp_ts > time.time():
                    revoke_access_token(payload["jti"], exp_ts)
            except Exception:
                pass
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
