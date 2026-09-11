# Auth Overhaul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the single-token auth system with verified-email signup, rotating refresh sessions, OTP password reset, and Google login.

**Architecture:** Short-lived HS256 access JWTs (15 min, `jti`+`ver` claims) plus single-use rotating opaque refresh tokens with reuse detection; email OTP for verify/reset via the existing SMTP service; backend-driven Google OIDC code flow; HttpOnly cookies for browsers with Bearer fallback for API clients. Delivered as 3 stacked PRs (each independently green-gated and revertable) because PR-2 builds on PR-1 and PR-3 on PR-2 — one plan file, phased execution.

**Tech Stack:** FastAPI + SQLAlchemy 2.x + Alembic + PostgreSQL, python-jose (HS256), bcrypt (cost 12, keep), authlib 1.x (new, pin exact version via `pip index versions authlib` before adding to `requirements.txt`), Next.js 14 frontend, existing SMTP email service.

**Spec:** `docs/superpowers/specs/2026-09-11-auth-overhaul-design.md` — executors read both; on any conflict the spec wins.

## Global Constraints

- Branch `feature/auth-overhaul` off `develop`; Conventional Commits (`feat(auth): ...`); no direct pushes.
- `VERSION` in `src/config.py` stays `"0.2.0"`; CHANGELOG entries go under `[Unreleased]` only.
- Terminal state is merge into `develop`. No `develop` → `main` merge and no tags (owner does both).
- Each phase ends green: `ruff check src/`, `ruff format --check src/`, `mypy src/ --ignore-missing-imports --no-error-summary`, `bandit -r src/ -c pyproject.toml --severity-level medium`, full `pytest tests/`, plus the fresh-PostgreSQL migration gate (chain runs clean; no functional drift).
- Tests set `TESTING=true` via `tests/conftest.py`; never assert 429; browser tests keep the `requires_browser` skip guard.
- Never log or return OTP values, password hashes, or tokens. OTPs stored SHA-256-hashed with pepper.

---

## File Structure

New files and what each owns:
- `src/auth/tokens.py` — access/refresh creation, rotation, reuse detection, revocation (pure logic, no FastAPI).
- `src/auth/otp.py` — OTP generate/hash/verify, attempt caps, cooldowns (pure logic).
- `src/auth/oauth_google.py` — Google OIDC code exchange, ID-token verify, account-link guard.
- `src/models/auth_session.py` — `RefreshToken` + `EmailOTP` models (keeps `models/user.py` untouched).
- `tests/test_auth_tokens.py`, `tests/test_auth_otp.py`, `tests/test_auth_oauth.py`, `tests/test_auth_abuse.py` — one suite per phase plus abuse coverage.
- `frontend/src/app/(auth)/verify/page.tsx`, `forgot/page.tsx`, `reset/page.tsx`, `auth/callback/page.tsx` — new pages (extend whatever auth UI Task 1 finds; Task 1 maps existing files first).

Modified files:
- `src/api/routes/auth.py` — new endpoints; existing register/login extended, never broken mid-phase.
- `src/api/deps.py` — cookie transport, `ver` claim check, Origin check for cookie mutations, `require_verified` dependency.
- `src/models/user.py` — new columns only (additive).
- `src/config.py` — new env settings only: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `FRONTEND_URL`, `OTP_PEPPER`.
- `frontend/src/lib/api.ts`, `frontend/src/lib/auth.tsx` — cookie-first handling, new endpoint callers.
- `requirements.txt` — authlib pin only.
- `alembic/versions/` — one migration (PR-1); PR-2/PR-3 need no schema changes.
- `CHANGELOG.md` — `[Unreleased]` entries per phase.

---

## Phase 1 — Token architecture + session tables (PR-1)

### Task 1: Root-cause the tunnel signup failure

**Files:**
- Read-only: `frontend/src/lib/api.ts`, `frontend/src/lib/auth.tsx`, existing login/register UI (map every auth UI file first), `src/api/routes/auth.py`, Next.js rewrite config.
- Test: none (diagnostic task).

**Interfaces:**
- Consumes: live tunnel URL pattern from prior verification runs.
- Produces: written root-cause note (append 5 lines to this plan file under Task 1) + list of existing auth UI files later tasks extend.

- [ ] **Step 1: Reproduce against the local stack**
- [ ] **Step 2: Trace the failing hop (rewrite/proxy, validation, or swallowed error)**
- [ ] **Step 3: Record root cause + affected files in this plan file**

Run: `docker compose up -d` then exercise signup in browser devtools (Network tab).
Expected: root-cause note names the exact failing hop; later tasks fix it as part of their UI work.

- [ ] **Step 4: Commit (only if a trivial frontend fix falls out; otherwise no commit)**

```bash
git add docs/superpowers/plans/2026-09-11-auth-overhaul.md
git commit -m "docs(auth): record tunnel signup root cause"
```

> **Task 1 findings (executed):** Direct `POST /auth/register` → 201; same request via
> Next.js proxy `/api/auth/register` → 500 with `ECONNREFUSED 127.0.0.1:8000` in frontend
> logs. Root cause: `BACKEND_URL` is baked into the routes manifest at `npm run build`
> time and the Docker build runs without it, so the `http://localhost:8000` fallback is
> baked in. Fix in Task 10: pass `BACKEND_URL` as a build arg. Auth UI files:
> `app/(auth)/login/page.tsx`, `app/(auth)/signup/page.tsx`, `app/(auth)/layout.tsx`,
> `components/auth/AuthForm.tsx`, `lib/auth.tsx`, `lib/api.ts`.

### Task 2: Session tables migration

**Files:**
- Create: `alembic/versions/<id>_auth_sessions.py` (generate id via `alembic revision -m "auth sessions"`; down_revision is `e7f8a9b0c1d2`).
- Test: `tests/test_auth_tokens.py::test_migration_applies_cleanly` (runs `alembic upgrade head` on sqlite via existing test DB helpers, asserts `refresh_tokens` and `email_otps` tables exist).

**Interfaces:**
- Consumes: current head `e7f8a9b0c1d2`.
- Produces: `users.email_verified_at`, `users.failed_login_count`, `users.locked_until`, `users.password_changed_at`, `users.google_sub` (unique); `refresh_tokens` table; `email_otps` table; grandfather UPDATE.

- [ ] **Step 1: Write the failing test**

```python
def test_migration_applies_cleanly(db_engine):
    alembic_upgrade_head(db_engine)
    assert table_exists(db_engine, "refresh_tokens")
    assert table_exists(db_engine, "email_otps")
    assert column_exists(db_engine, "users", "email_verified_at")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_auth_tokens.py::test_migration_applications -v`
Expected: FAIL (tables do not exist).

- [ ] **Step 3: Write the migration**

```bash
alembic revision -m "auth sessions"
```

Migration `upgrade()`: `op.add_column` × 5 on `users` (`google_sub` String(255) nullable + unique index `ix_users_google_sub`); `op.create_table("refresh_tokens", id PK, user_id FK `users.id` CASCADE NOT NULL indexed, token_hash String(64) unique indexed, expires_at, rotated_from nullable, revoked_at nullable, ip String(45), user_agent String(500), created_at)`; `op.create_table("email_otps", id PK, user_id FK CASCADE NOT NULL indexed, purpose String(10) NOT NULL, otp_hash String(64) NOT NULL, expires_at NOT NULL, attempts Integer server_default "0", consumed_at nullable)`; grandfather `op.execute("UPDATE users SET email_verified_at = NOW() WHERE email_verified_at IS NULL")`. Mirror-image `downgrade()`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_auth_tokens.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add alembic/versions/<id>_auth_sessions.py tests/test_auth_tokens.py
git commit -m "feat(auth): session tables migration"
```

### Task 3: Token service (access + rotating refresh)

**Files:**
- Create: `src/auth/tokens.py`
- Modify: `src/auth.py` (add `create_access_token` `jti`/`ver` claims only; keep signature).
- Test: `tests/test_auth_tokens.py`

**Interfaces:**
- Consumes: `SECRET_KEY`, `ALGORITHM` from `src/auth.py`; `RefreshToken` model.
- Produces: `create_token_pair(db, user_id, ip, user_agent) -> TokenPair(access_token, refresh_token, refresh_expires_at)`; `rotate_refresh_token(db, raw_token, ip, user_agent) -> TokenPair` (raises `ReuseDetected` → caller revokes family); `revoke_token_family(db, user_id)`; `revoke_single_token(db, raw_token)`.

- [ ] **Step 1: Write the failing tests**

```python
def test_rotation_invalidates_old_token(db):
    pair = create_token_pair(db, user_id=1, ip="1.1.1.1", user_agent="t")
    with pytest.raises(ReuseDetected):
        rotate_refresh_token(db, pair.refresh_token, "1.1.1.1", "t")

def test_reuse_revoke_family_and_audit(db):
    # use token twice -> second use raises, family revoked, AuditLog row exists
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_auth_tokens.py -v`
Expected: FAIL with "cannot import name 'create_token_pair'".

- [ ] **Step 3: Write minimal implementation**

```python
import hashlib, hmac, secrets
from datetime import datetime, timedelta, timezone

REFRESH_DAYS, REMEMBER_DAYS = 7, 30

class ReuseDetected(Exception): ...

def _hash(raw: str) -> str:
    return hmac.new(SECRET_KEY.encode(), raw.encode(), hashlib.sha256).hexdigest()

def create_token_pair(db, user_id, ip, user_agent, remember=False):
    access = create_access_token({"sub": str(user_id), "jti": secrets.token_hex(8), "ver": 1})
    raw = secrets.token_hex(32)
    db.add(RefreshToken(user_id=user_id, token_hash=_hash(raw),
           expires_at=datetime.now(timezone.utc) + timedelta(days=REMEMBER_DAYS if remember else REFRESH_DAYS),
           ip=ip, user_agent=user_agent[:500]))
    db.commit()
    return TokenPair(access, raw)
```

`rotate_refresh_token`: hash incoming, look up unrevoked unexpired row; missing → `ReuseDetected`; else mark revoked, chain `rotated_from`, create fresh pair, return it. Reuse path: set `revoked_at` on all family rows + `AuditLog(action="auth.refresh_reuse")`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_auth_tokens.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/auth/tokens.py src/auth.py tests/test_auth_tokens.py
git commit -m "feat(auth): rotating refresh tokens with reuse detection"
```

### Task 4: Transport + verification gate in deps

**Files:**
- Modify: `src/api/deps.py` (cookie read, `ver` check, Origin check, `require_verified`).
- Test: `tests/test_auth_tokens.py` (append: cookie-authenticated request succeeds; missing-`ver` legacy token accepted; `ver` mismatch rejected; wrong-Origin cookie mutation rejected).

**Interfaces:**
- Consumes: `decode_access_token` from `src/auth.py`; `FRONTEND_URL` from settings.
- Produces: extended `get_current_user`/`get_current_user_id` (Bearer first, `careeros_at` cookie fallback; reject when token `ver` < user's password version); `require_verified` dependency (403 + `{"detail": "Email not verified", "resend": true}`); Origin enforcement for cookie-authed POST/PATCH/PUT/DELETE.

- [ ] **Step 1: Write the failing tests**

```python
def test_cookie_auth_accepted(client):
    client.set_cookie("careeros_at", make_valid_access_token())
    assert client.get("/auth/me").status_code == 200

def test_unverified_blocked(client, unverified_user_token):
    r = client.get("/dashboard/stats", headers=auth_header(unverified_user_token))
    assert r.status_code == 403
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_auth_tokens.py -v`
Expected: FAIL (401 on cookie; 200 for unverified).

- [ ] **Step 3: Write minimal implementation**

Read order in `get_current_user_id`: `Authorization: Bearer` header → else `request.cookies.get("careeros_at")` (needs `Request` param — add it). After decode: `if payload.get("ver", 0) < user_token_version: 401`. New `require_verified(current_user=Depends(get_current_user))` raising 403. Origin check helper applied in routes that mutate under cookie auth.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_auth_tokens.py tests/test_production.py -v`
Expected: PASS (existing dep tests unaffected).

- [ ] **Step 5: Commit**

```bash
git add src/api/deps.py tests/test_auth_tokens.py
git commit -m "feat(auth): cookie transport, token versioning, verified gate"
```

### Task 5: Login/logout/refresh endpoints + CHANGELOG + PR-1 gates

**Files:**
- Modify: `src/api/routes/auth.py` (login issues pair + cookies; `POST /auth/refresh`, `POST /auth/logout`, `POST /auth/logout-everywhere`).
- Modify: `CHANGELOG.md` (add PR-1 bullets under `[Unreleased]` → `### Added`).
- Test: extend `tests/test_auth_tokens.py` (refresh rotates cookie; logout clears + revokes; logout-everywhere kills family).

**Interfaces:**
- Consumes: Task 3 + Task 4 functions.
- Produces: working session endpoints; login keeps 60-min-legacy response shape plus `Set-Cookie` headers and refresh payload.

- [ ] **Step 1: Write the failing tests**

```python
def test_refresh_rotates_and_old_dies(client):
    r1 = client.post("/auth/refresh", cookies={"careeros_rt": rt})
    assert r1.status_code == 200
    r2 = client.post("/auth/refresh", cookies={"careeros_rt": rt})
    assert r2.status_code == 401
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_auth_tokens.py -v`
Expected: FAIL with 404 (no route).

- [ ] **Step 3: Write minimal implementation**

Login: after password verify → `create_token_pair` → `Set-Cookie: careeros_at=<access>; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=900` and `careeros_rt` with `Max-Age=604800` (or 2592000 when `remember=true` in body). Refresh: read `careeros_rt` cookie (or `refresh_token` body field for API clients) → rotate → set new cookies. Logout: revoke single + clear both cookies (expired, same Path). Logout-everywhere: `revoke_token_family`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_auth_tokens.py -v`
Expected: PASS.

- [ ] **Step 5: Run PR-1 gates + commit**

Run: `ruff check src/`, `ruff format --check src/`, `mypy src/ --ignore-missing-imports --no-error-summary`, full `pytest tests/`, fresh-PG `alembic upgrade head`.
Expected: all green.

```bash
git add src/api/routes/auth.py tests/test_auth_tokens.py CHANGELOG.md
git commit -m "feat(auth): session endpoints"
```

---

## Phase 2 — Email OTP verify/reset + lockout (PR-2)

### Task 6: OTP service

**Files:**
- Create: `src/auth/otp.py`
- Test: `tests/test_auth_otp.py`

**Interfaces:**
- Consumes: `EmailOTP` model; `OTP_PEPPER` env (fallback: `JWT_SECRET_KEY` — document in code comment why fallback exists).
- Produces: `issue_otp(db, user_id, purpose) -> str` (returns plaintext once; stores SHA-256 hash; 10-min expiry; enforces 60s resend cooldown by raising `CooldownActive`); `verify_otp(db, user_id, purpose, code) -> bool` (constant-time compare, max 5 attempts then `TooManyAttempts`, marks `consumed_at` single-use).

- [ ] **Step 1: Write the failing tests**

```python
def test_wrong_code_fails_and_counts_attempts(db):
    code = issue_otp(db, 1, "verify")
    assert verify_otp(db, 1, "verify", "000000") is False
    assert verify_otp(db, 1, "verify", code) is True
    assert verify_otp(db, 1, "verify", code) is False  # consumed
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_auth_otp.py -v`
Expected: FAIL with "cannot import name 'issue_otp'".

- [ ] **Step 3: Write minimal implementation**

```python
import hashlib, hmac, os, secrets
from datetime import datetime, timedelta, timezone

OTP_TTL_MIN, OTP_MAX_ATTEMPTS, RESEND_COOLDOWN_S = 10, 5, 60

def _otp_hash(code: str) -> str:
    pepper = os.getenv("OTP_PEPPER", os.environ["JWT_SECRET_KEY"])
    return hmac.new(pepper.encode(), code.encode(), hashlib.sha256).hexdigest()

def issue_otp(db, user_id, purpose):
    code = f"{secrets.randbelow(1_000_000):06d}"
    # raise CooldownActive if a live OTP issued < 60s ago
    db.add(EmailOTP(user_id=user_id, purpose=purpose, otp_hash=_otp_hash(code),
                    expires_at=datetime.now(timezone.utc) + timedelta(minutes=OTP_TTL_MIN)))
    db.commit()
    return code
```

`verify_otp`: fetch latest live row for (user, purpose); none/expired → False; attempts >= 5 → raise; `hmac.compare_digest` → on success set `consumed_at`, True.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_auth_otp.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/auth/otp.py tests/test_auth_otp.py
git commit -m "feat(auth): email OTP issue/verify service"
```

### Task 7: Signup verification + lockout + audit

**Files:**
- Modify: `src/api/routes/auth.py` (`POST /auth/verify`, `POST /auth/resend`, login lockout, `failed_login_count`/`locked_until` handling, `AuditLog` writes, lockout + reuse security emails via existing SMTP service).
- Modify: register flow (create user unverified; send OTP; login returns 403 until verified).
- Test: `tests/test_auth_otp.py` + `tests/test_auth_abuse.py` (new file: enumeration resistance, OTP brute-force cap, lockout).

**Interfaces:**
- Consumes: Task 6 OTP service; existing SMTP `email_service`; `AuditLog` model (`AuditLog(user_id=, action=, resource=, ip_address=)`).
- Produces: verified-gate enforced by `require_verified` on all routers (swap `get_current_user` → `require_verified` where the route requires a verified human; keep service routes as-is).

- [ ] **Step 1: Write the failing tests**

```python
def test_register_then_login_blocked_until_verified(client):
    r = client.post("/auth/register", json={...})
    assert r.status_code == 201
    me = client.get("/auth/me", headers=auth_header(r.json()["access_token"]))
    assert me.status_code == 403

def test_login_lockout_after_five_failures(client):
    for _ in range(5):
        assert client.post("/auth/login", json=bad).status_code == 401
    assert client.post("/auth/login", json=bad).status_code == 423
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_auth_otp.py tests/test_auth_abuse.py -v`
Expected: FAIL (login succeeds unverified; 6th attempt still 401).

- [ ] **Step 3: Write minimal implementation**

Register: `email_verified_at=None`, issue OTP, send mail (failure to send must not fail registration — log + allow resend). Login: check `locked_until` first (423 + `Retry-After`); wrong password increments `failed_login_count`, locks at 5 (15 min), sends lockout email, writes audit; success resets counter. Swap router dependencies to `require_verified`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_auth_otp.py tests/test_auth_abuse.py tests/test_e2e_mvp.py -v`
Expected: PASS (e2e proves no regression in protected flows).

- [ ] **Step 5: Commit**

```bash
git add src/api/routes/auth.py tests/test_auth_otp.py tests/test_auth_abuse.py
git commit -m "feat(auth): verification gate, lockout, audit"
```

### Task 8: Forgot/reset flow + password policy + CHANGELOG + PR-2 gates

**Files:**
- Modify: `src/api/routes/auth.py` (`POST /auth/forgot` generic response, `POST /auth/reset` with 15-minute single-use token), request schemas (`password: str = Field(min_length=12)`), optional HIBP k-anonymity check (2s timeout, fail-open).
- Modify: `CHANGELOG.md` (PR-2 bullets).
- Test: `tests/test_auth_otp.py` (reset happy path; unknown email still 200-shaped generic response; reset bumps `ver` killing old sessions).

**Interfaces:**
- Consumes: Task 6 + Task 7.
- Produces: complete password lifecycle; reset invalidates all sessions via `password_changed_at` + token `ver` bump.

- [ ] **Step 1: Write the failing tests**

```python
def test_forgot_unknown_email_looks_identical(client):
    r1 = client.post("/auth/forgot", json={"email": "nobody@x.com"})
    r2 = client.post("/auth/forgot", json={"email": real})
    assert r1.status_code == r2.status_code == 200
    assert r1.json() == r2.json()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_auth_otp.py -v`
Expected: FAIL with 404 (no route).

- [ ] **Step 3: Write minimal implementation**

Forgot: look up user; if found, issue `reset` OTP + email; always return `{"detail": "If an account exists, a code was sent"}`. Reset: verify OTP → issue reset JWT (`purpose: "reset"`, 15 min) → `POST /auth/reset` with reset token + new password → set hash, `password_changed_at=now`, revoke family.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_auth_otp.py tests/test_auth_abuse.py -v`
Expected: PASS.

- [ ] **Step 5: Run PR-2 gates + commit**

Run: ruff, format check, mypy, bandit, full `pytest tests/`, fresh-PG migration gate.
Expected: all green.

```bash
git add src/api/routes/auth.py src/api/schemas/auth.py tests/test_auth_otp.py tests/test_auth_abuse.py CHANGELOG.md
git commit -m "feat(auth): OTP password reset"
```

---

## Phase 3 — Google OIDC + frontend (PR-3)

### Task 9: Google OIDC backend

**Files:**
- Modify: `requirements.txt` (add `authlib==<exact from pip index>`).
- Create: `src/auth/oauth_google.py`
- Modify: `src/api/routes/auth.py` (`GET /auth/google/login`, `GET /auth/google/callback`), `src/config.py` (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `FRONTEND_URL`).
- Test: `tests/test_auth_oauth.py` (mocked provider: new-user creation, verified-email auto-link, unverified-email rejection, takeover guard requiring password confirm).

**Interfaces:**
- Consumes: `create_token_pair`, `AuditLog`, `User`/`google_sub`.
- Produces: `build_authorize_url(state, nonce, code_challenge) -> str`; `exchange_and_verify(code, code_verifier, nonce) -> GoogleProfile(email, email_verified, sub, name)`; link-or-create logic in the callback route setting the same cookies as login.

- [ ] **Step 1: Write the failing tests**

```python
def test_google_new_user_created_verified(client, mock_google):
    r = client.get("/auth/google/callback?code=x&state=y")
    assert r.status_code in (302, 200)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_auth_oauth.py -v`
Expected: FAIL with 404 (no route).

- [ ] **Step 3: Write minimal implementation**

Login route: generate `state`/`nonce`/PKCE pair, stash in short-lived signed cookie, redirect to Google. Callback: validate state, exchange code, verify ID token signature + `aud` + `nonce` + expiry; if `email_verified` and email matches existing user → set `google_sub`, `email_verified_at`, issue pair; if email matches but Google-unverified → 403 takeover guard; else create user with random unusable bcrypt hash + verified email + profile/subscription rows like register.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_auth_oauth.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add requirements.txt src/auth/oauth_google.py src/api/routes/auth.py src/config.py tests/test_auth_oauth.py
git commit -m "feat(auth): Google OIDC login"
```

### Task 10: Frontend auth flows

**Files:**
- Create: `frontend/src/app/(auth)/verify/page.tsx`, `forgot/page.tsx`, `reset/page.tsx`, `auth/callback/page.tsx` (if Task 1 found existing auth UI elsewhere, extend those files instead and note the paths here).
- Modify: `frontend/src/lib/api.ts` (verify/resend/forgot/reset/Google-login-URL callers), `frontend/src/lib/auth.tsx` (cookie-first: drop manual `localStorage` token writes, keep Bearer fallback; `unverified`/`locked` states).
- Test: manual browser pass against local stack (register → OTP → login → refresh → forgot → Google button renders + callback route exists).

**Interfaces:**
- Consumes: backend routes from Tasks 5/8/9.
- Produces: working UI for every flow; no token in JS-accessible storage for browser sessions.

- [ ] **Step 1: Build verify + forgot + reset pages (follow existing component patterns)**

```tsx
// verify/page.tsx: 6-digit input, POST /auth/verify, error + resend-with-cooldown UI
```

- [ ] **Step 2: Switch auth context to cookie-first**

Remove `localStorage.setItem("careeros_token", ...)` writes; rely on `Set-Cookie` (keep `getToken()` Bearer fallback for API-style callers).

- [ ] **Step 3: Manual verification pass**

Run: local stack + browser devtools Network tab through all flows.
Expected: signup failure from Task 1 gone; each flow works end to end.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/app/ frontend/src/lib/api.ts frontend/src/lib/auth.tsx
git commit -m "feat(auth): frontend verification and OAuth flows"
```

### Task 11: Abuse E2E, CHANGELOG, PR-3 gates, handoff

**Files:**
- Modify: `CHANGELOG.md` (PR-3 bullets).
- Test: `tests/test_auth_abuse.py` (append: refresh-reuse revokes family + sends alert; OTP brute-force capped at 5; Google unverified-email link rejected).

**Interfaces:**
- Consumes: all prior tasks.
- Produces: abuse suite green; terminal state = merge into `develop` (no main merge, no tags — owner handles both).

- [ ] **Step 1: Write the failing abuse tests**

```python
def test_refresh_reuse_kills_family_and_alerts(client, mailbox):
    # use rotated token again -> 401, family revoked, security email queued
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_auth_abuse.py -v`
Expected: FAIL (no revocation/alert).

- [ ] **Step 3: Wire reuse alert email into rotation path + verify**

Reuse branch in `rotate_refresh_token` caller: revoke family, `AuditLog`, queue security email via SMTP service.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_auth_abuse.py -v`
Expected: PASS.

- [ ] **Step 5: Run full gates + commit**

Run: ruff, format check, mypy, bandit, pip-audit, full `pytest tests/`, fresh-PG migration gate (`upgrade head` clean, `alembic check` shows only pre-documented noise), production compose smoke (register → verify → login → refresh).
Expected: all green.

```bash
git add tests/test_auth_abuse.py CHANGELOG.md
git commit -m "feat(auth): abuse coverage and changelog"
```
