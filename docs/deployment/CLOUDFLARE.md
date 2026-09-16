# Cloudflare — Frontend, DNS, WAF (DEP-004/016)

> Frontend: Next 14.2 `output:standalone`, rewrites `/api/:path* → BACKEND_URL`. `BACKEND_URL` is baked at `npm run build` (see `frontend/Dockerfile:15-17`), so per-env builds are required.

## 1. Deployment method decision (Next 14.2)

- **Chosen for beta:** Docker `standalone` image (`frontend/Dockerfile`, existing) on the AWS host's `frontend` profile, behind Cloudflare proxy (DNS-proxied origin, same as API). **Why:** verified 2026-09-15 that the Workers path is blocked — latest `@opennextjs/cloudflare` (1.x) requires Next ≥15.5 while the repo is Next 14.2, and the last Next-14-compatible line (0.6.x) ships known **CVE-2025-6087** (SSRF via `/_next/image`, CVSS 9.1/7.8, fixed only in ≥1.3.0). Shipping a known-critical adapter to the prod edge violates the no-weakened-security rule, so Workers is deferred, not forced.
- **Follow-up (post-beta):** upgrade Next 14 → 15+, then adopt `@opennextjs/cloudflare@≥1.3.0` on Workers with `remotePatterns` allowlist. Tracked as P1 in the go-live ledger.
- **Rejected:** Pages static export (`output:export`) — would force removal of SSR/rewrites/middleware; out of scope.
- Per-env `BACKEND_URL` baked at `npm run build` (see `frontend/Dockerfile:15-17`):
  - production: `BACKEND_URL=https://api.domain.com` (or `http://web:8000` when same-host proxied — decide at cutover; edge test proves it)
  - preview/staging: staging API host
- Consequence for compose: the `frontend` service stays in the **base** compose for beta (do NOT exclude it yet). `docker-compose.prod.yml` profile-gating of frontend takes effect only after the Workers migration. Until then, deploy with base compose + prod env overrides.

## 2. API wiring decision

- **Chosen:** same-origin rewrite `app.domain.com/api/* → https://api.domain.com/*` (Workers route / `next.config.js` rewrite preserved with prod `BACKEND_URL`). **Why:** avoids CORS/cookie cross-site friction, keeps `NEXT_PUBLIC_API_URL=/api` unchanged from dev, smallest app change.
- **Fallback:** if rewrite unreliable on Workers, set `NEXT_PUBLIC_API_URL=https://api.domain.com` + strict CORS allowlist + `credentials:include` audit. One mechanism in prod — never both, never `localhost:8000`.
- Auth/cookie implications: bearer tokens preferred cross-subdomain; if HttpOnly cookies used, require `Secure`, `HttpOnly`, `SameSite=None` (cross-site) or `Lax` (same-site rewrite), correct `Domain`, HTTPS-only. Test login/refresh on real `app.`+`api.` hosts — localhost behavior does not count.

## 3. Environments

| Env | Frontend | API | R2 prefix | Notes |
|---|---|---|---|---|
| development | `npm run dev` localhost:3000 | localhost:8000 | local disk | existing compose |
| preview | Workers preview URL per PR | staging API | staging bucket/prefix | auto per PR |
| production | `app.domain.com` (+ apex) | `https://api.domain.com` | prod bucket | `main` only |

Audit every `NEXT_PUBLIC_*` before each prod build — public by definition. Forbidden: JWT/LLM/Google-secret/Telegram/R2-secret/AWS/DB values.

## 4. DNS records (zone: `domain.com`, all proxied unless noted)

| Host | Type | Target | Proxy | Purpose |
|---|---|---|---|---|
| `@` | CNAME/ALIAS | Workers frontend (`app`) | ON | apex → app (or redirect) |
| `www` | CNAME | `domain.com` | ON | redirect to apex |
| `app` | CNAME | Workers deployment | ON | primary app |
| `api` | A | AWS Elastic IP | ON | backend origin (hidden) |

TLS: `Full (strict)`, min 1.2, Always-Use-HTTPS + HSTS on. Origin: Caddy with Cloudflare origin cert (or Let's Encrypt; strict validation required).

## 5. WAF / security

- Managed ruleset ON, Bot Fight Mode ON (monitor for false positives on upload/apply flows), request-size limit (e.g. 12 MB to cover 10 MB resume cap + multipart overhead).
- Rate limits (adjust after staging): `/auth/login`, `/auth/register`, `/auth/reset` (e.g. 10 req/min/IP), upload + LLM-generate endpoints (e.g. 20 req/min/user). App-level Redis limits stay authoritative.
- Cache rules: `/_next/static/*`, `/public/*` cache; `/api/*` + authed pages bypass. No cache of signed R2 URLs.
- Google OAuth console: authorized origin `https://app.domain.com`, redirect `https://api.domain.com/auth/google/callback` (exact; must match `GOOGLE_REDIRECT_URI`).

## 6. Verification

- `dig + curl -I https://app.domain.com`, `https://api.domain.com/health`, `https://api.domain.com/ready`, login→upload→download smoke via edge (not direct origin).
- Cutover order: origin healthy direct → frontend healthy → DNS → TLS active → edge API test → edge app test → auth test → full smoke.
