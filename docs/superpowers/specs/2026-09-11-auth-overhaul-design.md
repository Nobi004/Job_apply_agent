# Auth Overhaul — Design Spec

- **Date:** 2026-09-11
- **Status:** Approved design, awaiting implementation plan
- **Branch:** `feature/JAA-MVP-deploy-readiness` (work continues on this branch family; see §10)
- **App version:** stays `v0.2.0` (no bump, per owner decision)

## Decisions log (owner-approved)

1. OTP channel: **email OTP only** (no SMS vendor, no TOTP authenticator).
2. OAuth providers: **Google only** (architecture leaves room for more).
3. App version pinned at `v0.2.0` — no bump as part of this work.
4. No `develop` → `main` merge and no tag creation in this work — owner does both manually.
5. Approach: full professional auth (Option A). Minimal-hardening (B) and passwordless-first (C) rejected with reasons in chat.

## 1. Background and motivation

A sign-up request failed on the live tunnel. The API-level register endpoint provably returns 201 (verified during the production-simulation gate), so the leading hypothesis is a frontend-side failure (rewrite/proxy path, validation, or swallowed error). Root-causing it is step zero of implementation. The deeper finding driving this redesign: the current auth subsystem (single 60-minute Bearer JWT in `localStorage`, no email verification, no password reset, no OAuth, no revocation) does not meet a professional security bar.

## 2. Goals / non-goals

Goals: verified-email signup, secure sessions with revocation, OTP password reset, Google login, brute-force and enumeration resistance, full audit trail. Non-goals: SMS, TOTP, magic links, WebAuthn, extra OAuth providers, CAPTCHA (deferred; rate limits + lockout cover v1).

## 3. Threat model

Defend against credential stuffing/breach replay, login and OTP brute force, account enumeration, token theft (XSS) and replay, CSRF on cookie flows, Google-link account takeover, and email bombing. Out of scope: device attestation, WebAuthn (Phase-2 candidate).

## 4. Data model (one migration)

- `users`: add `email_verified_at` (nullable timestamptz), `failed_login_count` (int, default 0), `locked_until` (nullable), `password_changed_at` (nullable), `google_sub` (unique, nullable).
- New `refresh_tokens`: id, `user_id` FK users.id CASCADE, `token_hash`, `expires_at`, `rotated_from` (nullable self-ref), `revoked_at` (nullable), `ip`, `user_agent`, created_at.
- New `email_otps`: id, `user_id` FK CASCADE, `purpose` (`verify`|`reset`), `otp_hash` (SHA-256 + server pepper, never plaintext), `expires_at`, `attempts` (default 0), `consumed_at` (nullable).
- Reuse existing `AuditLog` for auth events (login, logout, refresh reuse, lockout, verify, reset, OAuth link).
- Existing users: grandfather `email_verified_at = migration timestamp` with a comment in the migration (avoids lockout; no password changes forced).

## 5. Token architecture

- Access JWT: 15-minute expiry, HS256, claims `sub`, `jti` (unique per token), `ver` (password version, starts at 1). Missing `ver` (pre-overhaul tokens) is treated as version 0 and accepted until natural expiry (max 60-minute overlap, no forced logout storm).
- Refresh: opaque 256-bit random, SHA-256-hashed at rest, single-use rotation. Reuse of a rotated token revokes the whole token family and triggers a security email (reuse detection).
- Lifetimes: refresh 7 days; "remember me" extends to 30 days.
- Transport: `HttpOnly; Secure; SameSite=Lax` cookies for browser flows; `Authorization: Bearer` accepted for API clients (same validator in `deps.py`).
- Logout revokes the current refresh token and clears the cookie. "Sign out everywhere" revokes the whole family.
- CSRF: `SameSite=Lax` plus strict `Origin` check on cookie-authenticated mutations.

## 6. Flows

- **Signup:** create user (inactive until verified) + profile/subscription as today → send 6-digit email OTP (10-minute expiry, max 5 attempts, 60-second resend cooldown) → verify → active. Login before verification returns 403 with a resend path.
- **Login:** password check → after 5 failures lock account 15 minutes + send lockout email → on success issue token pair.
- **Refresh/logout:** rotate on each refresh use; logout revokes + clears cookie.
- **Forgot password:** request endpoint always returns a generic response (no enumeration) → OTP email → verify → single-use reset token (15-minute expiry) → set new password → invalidate all sessions (bump token `ver`).
- **Google:** backend-driven OIDC authorization-code flow with `state` + PKCE + `nonce`. Auto-link an existing account only when Google's `email_verified` is true AND the email matches; otherwise require password confirmation first (takeover guard). New Google users get a random unusable bcrypt hash and `email_verified_at` set.

## 7. Password and abuse rules

Minimum 12 characters, no complexity theater. Optional HaveIBeenPwned k-anonymity breach check, non-blocking. Keep the existing login rate limiter (5 attempts / 15 min per IP); add stricter OTP limits (10 requests/hour per IP, 5 verify attempts per code). Every auth event writes an `AuditLog` row with IP.

## 8. Frontend changes

New pages: verify-OTP, forgot-password, reset-password, Google button + OAuth callback handler. Move token handling to cookie-first (keep Bearer fallback for API-style usage). Auth context gains `unverified` and `locked` states with user-facing copy. First implementation step: root-cause the current tunnel signup failure (suspected frontend rewrite/proxy or swallowed validation error).

## 9. Email

Reuse the existing SMTP service for four templates: verification OTP, reset OTP, lockout alert, refresh-reuse security alert. No new vendor.

## 10. Git workflow and version strategy

- Work happens on `feature/auth-overhaul` off `develop`, delivered as 3 stacked PRs (PR-1: token architecture + refresh + migrations; PR-2: email-OTP verify/reset + lockout/audit; PR-3: Google OIDC + frontend), each green-gated and independently revertable. No direct pushes.
- Each PR passes CI green plus the fresh-PostgreSQL migration gate (chain runs clean; no functional drift).
- `VERSION` stays `"0.2.0"`; CHANGELOG entries go under `[Unreleased]` (no new version heading).
- Terminal state of this work: merge into `develop`. The `develop` → `main` merge and tag creation are explicitly out of scope (owner does both manually).

## 11. Testing strategy

Unit tests (OTP lifecycle, rotation/reuse detection, lockout math, takeover-link guard), integration tests (full flows against SQLite via `create_all`, matching existing suite conventions, `TESTING=true` bypass applies), and E2E abuse tests (enumeration resistance, OTP brute-force cap, refresh reuse revocation, unverified-login 403). Google flow tested with a mocked OIDC provider; no live Google dependency in CI.

## 12. Rollout and existing users

Migrations are additive (new tables/columns only; grandfather update for `email_verified_at`). Deploy order follows the stacked PRs. Rollback = revert PR (tables unused until PR-3 frontend ships; refresh/OTP paths inert without callers).

## 13. Explicitly deferred

SMS OTP, TOTP authenticator support, magic links, WebAuthn, additional OAuth providers, CAPTCHA, forced password rotation.

## 14. Open questions

None. All forks resolved during design (see Decisions log).
