# CareerOS External AI Integration — Readiness Audit

**Date:** 2026-11-01
**Branch:** `codex/azure-free-demo` @ `f095808`
**Scope:** ChatGPT Custom GPT Actions + Claude MCP connector
**Method:** Static repository inspection, route-table introspection, schema-vs-implementation diff, and execution of existing tests. No code was modified for this audit.

Classification key: `IMPLEMENTED` · `PARTIALLY IMPLEMENTED` · `MISSING` · `UNVERIFIED`

---

## 1. Existing implementation and file paths

| Area | File(s) | Status |
|---|---|---|
| OAuth2 authorization server (codes, tokens, revocation, PKCE hook) | `src/integrations/oauth.py` | IMPLEMENTED (see §5 findings) |
| Tool definitions with per-tool scope | `src/integrations/tools.py` (11 `ToolDef`s) | IMPLEMENTED |
| User-scoped service layer | `src/integrations/services.py` | IMPLEMENTED |
| MCP streamable-HTTP server for Claude | `src/integrations/mcp_server.py` (`/integrations/mcp`) | IMPLEMENTED |
| GPT OAuth endpoints + 11 tool routes + scope gate | `src/api/routes/integrations.py` | IMPLEMENTED |
| OpenAPI schema export for ChatGPT | `src/api/routes/openapi_export.py` (`GET /gpt-schema.json`) | IMPLEMENTED |
| Command log read APIs | `src/api/routes/integration_logs.py` | IMPLEMENTED |
| Shared `OAuthError` → RFC 6749 handler | `src/api/error_handlers.py` | IMPLEMENTED |
| Models | `src/models/oauth.py`, `src/models/integration_command_log.py` | IMPLEMENTED |
| DB migration + client seed | `alembic/versions/z1y2x3w4v5u6_add_oauth_integrations.py` | IMPLEMENTED |
| Session auth dependencies | `src/api/deps.py` | IMPLEMENTED |
| Setup docs | `docs/integrations/CHATGPT_CONNECTOR.md`, `docs/integrations/CLAUDE_CONNECTOR.md` | IMPLEMENTED |

## 2. Application entrypoints and route registration

Two entrypoints exist; **Azure production runs the second**:

- `src/api/main.py` (`src.api.main:app`) — full app. Registers `integrations_schema_router` (line 209), `integrations_router` (206), `mcp_router` (211). No router-level auth; each route declares its own.
- `src/api/free_demo.py` (`src.api.free_demo:app`) — Azure F1 demo entrypoint. Registers all connector routers (lines 155–158), seeds `oauth_clients` in lifespan (line 75, needed because SQLite `create_all` never runs the alembic seed), and blocks the shared `demo@example.com` account from `/integrations/authorize` via the demo-policy middleware (line 96). The catch-all 403 (line 161) sits **after** the connector routes, so they are reachable.

Route-table introspection of `main.app` (186 total paths) confirms all connector endpoints are registered; `tests/test_free_demo_connector.py` confirms the same on the demo entrypoint.

## 3. Expected endpoints

| Expected | Actual | Status |
|---|---|---|
| `GET /gpt-schema.json` | `src/api/routes/openapi_export.py:47`, public | IMPLEMENTED |
| `/api/integrations/authorize` | Backend `GET /integrations/authorize` (`integrations.py:189`); browser URL is frontend `{FRONTEND_URL}/api/integrations/authorize` via the Next.js `/api/:path*` rewrite (`frontend/next.config.js`). Anonymous browsers 302 → frontend `/login?next=…` → back into the flow → 302 to client callback with `code` & `state`. | IMPLEMENTED |
| `POST /integrations/token` | `integrations.py:265`; accepts RFC 6749 form-encoded **and** JSON; `authorization_code`, PKCE variant, and `refresh_token` grant types | IMPLEMENTED |
| (extra) `POST /integrations/revoke`, `POST /integrations/disconnect`, `GET /integrations/clients`, `POST /integrations/test` | `integrations.py:296/310/139/321` | IMPLEMENTED |
| (extra) `GET/POST /integrations/mcp` | `mcp_server.py:143/156` | IMPLEMENTED |
| (extra) `GET /integrations/logs`, `GET /integrations/logs/{id}` | `integration_logs.py:37/58` | IMPLEMENTED |

## 4. OpenAPI schema accuracy

Generated schema (`gpt_schema()`) diffed against `list_tools()` and the live route table:

- 11 tool routes ↔ 11 schema paths — **exact match, no invented or missing operations**.
- Every operation declares `security: [{"oauth2": [<tool scope>]}]`.
- All 8 audit-specified scopes are declared. **Extra:** `jobs:write` is declared but not required by any tool (harmless but unused — remove or wire up).
- `servers`: production Azure API origin + `http://localhost:8000`.
- `tokenUrl`: `{PRODUCTION_API_URL}/integrations/token` (hard-coded constant, correct).
- `authorizationUrl`: `{FRONTEND_URL or http://localhost:3000}/api/integrations/authorize` — see risk R1.

Status: **IMPLEMENTED** (accurate), with R1 (env-dependent URL) and the `jobs:write` divergence.

## 5. OAuth flow and security findings

**Token lifecycle** (`src/integrations/oauth.py`):
- Authorization codes: `secrets.token_urlsafe(32)`, sha256-hashed at rest, 10-minute lifetime, **single-use** (consumed on exchange, `exchange()` line 227).
- Access tokens: opaque, hashed at rest, 1-hour lifetime. Refresh tokens: 30-day, **rotated** on use (old row revoked, `refresh()` line 296).
- Revocation: single-token `revoke()`; per-user-per-client `revoke_user_grants()` backing `POST /integrations/disconnect`.
- `validate_token()` rejects missing, expired, and revoked tokens (401 `invalid_token`).
- A `jwt_access_token` is also returned but the DB-backed opaque token is the source of truth for connector calls.
- No duplicate auth system: session auth (`src/auth.py` JWT + cookie, `deps.py`) and connector OAuth are separate concerns sharing only the `User` table. Connector tool routes authenticate **only** via the connector Bearer token, never the session.

**Findings:**

| ID | Finding | Severity | Classification |
|---|---|---|---|
| F1 | **PKCE is not actually verified.** `exchange_pkce()` (line 233) ignores `code_verifier` and delegates to `exchange()`; `authorize()` accepts but never stores `code_challenge`. The schema/doc advertise PKCE; a verifier is not required and not checked. | High | PARTIALLY IMPLEMENTED |
| F2 | **Token-type confusion.** Codes, access tokens, and refresh tokens are rows in the same `oauth_grants` table with no type discriminator. A refresh token presented as an authorization `code` to `/token` would be consumed and exchanged; a refresh token also passes `validate_token()` as an access token (30-day "access"). | Medium | PARTIALLY IMPLEMENTED |
| F3 | `POST /integrations/token` performs no `redirect_uri` check on exchange (RFC 6749 §4.1.3 expects it when supplied at authorize). Mitigated by single-use hashed codes. | Low | PARTIALLY IMPLEMENTED |
| F4 | `authorize()` accepts an **empty** `redirect_uri` (`_redirect_uri_allowed` returns `True` for empty). Non-empty values are correctly restricted to the registered **https origin** (ChatGPT's per-GPT callback path cannot be pre-registered — this is the right trade-off, but empty should be rejected for browser flows). | Low | PARTIALLY IMPLEMENTED |
| F5 | `response_type` is not validated on `/authorize` (should require `code` for the browser redirect path). | Low | PARTIALLY IMPLEMENTED |
| F6 | `POST /integrations/revoke` requires a session (`get_current_user`) but does not verify the revoked token belongs to that user. Standard RFC 7009 allows public clients to revoke; impact is a nuisance oracle. | Low | IMPLEMENTED (gap noted) |
| F7 | Mixed naive/aware datetimes: `oauth._now()` is naive `utcnow()`; `_connection_status()` compares against aware `datetime.now(timezone.utc)`. Works on SQLite (current demo); would raise on PostgreSQL. | Low (demo is SQLite) | UNVERIFIED on Postgres |
| F8 | `_client_for_user()` (`integrations.py:422`) attributes each logged command to the client owning the user's **most recent** grant. If a user connects both ChatGPT and Claude, commands can be logged under the wrong client. | Low (attribution accuracy) | PARTIALLY IMPLEMENTED |

**Enforcement evidence:**
- Scope gate on every GPT tool route (`_run_tool` line 360–381): 403 `insufficient_scope` **and the rejection is logged**.
- Bearer token required per call (`_require_bearer_token`, 401 on missing).
- MCP: every JSON-RPC method validates the Bearer token (`mcp_server.py:64-68`); `tools/list` filters to granted scopes; `tools/call` enforces the tool scope.
- `require_verified` (email verified) enforced on `/authorize` (line 211), `/disconnect`, `/test`, and the logs routes; unverified users get 403.

## 6. User-level data isolation

Every service function takes `user_id` and filters at the query level (`services.py`):

- `svc_scan_library_resume` — `Resume.id == resume_id, Resume.user_id == user_id` (line 101) → 404 otherwise.
- `svc_get_applications` — `ApplicationRepository.get_all/get_by_status(user_id=…)`.
- `svc_create_application` — existing-app check and resume ownership both scoped by `user_id` (lines 182, 193).
- `svc_generate_resume` / `svc_generate_cover_letter` — `repo.get_by_id(application_id, user_id=user_id)` (lines 219, 267).
- `svc_get_digest` / `svc_send_digest` — `SearchRun.user_id == user_id` (lines 312, 417); follow-ups scoped by `user_id` (line 380).
- Command logs: list and detail endpoints filter `user_id == current_user.id` (`integration_logs.py:47, 69`); tested (`test_get_command_logs_returns_own_logs_only`).

Status: **IMPLEMENTED** by inspection. Note: no dedicated cross-user test exists for the *tool* routes themselves (only for logs) — see §8.

## 7. Azure deployment configuration

- Workflow `.github/workflows/deploy-azure-demo.yml` builds backend + frontend and deploys via `scripts/azure_demo_cicd.py` to two F1 apps: backend `careeros-api-nobi`, frontend `careeros-app`.
- **Which app hosts what:**
  - `GET /gpt-schema.json`, `POST /integrations/token`, tool routes, `POST /integrations/mcp` → **backend** (`careeros-api-…azurewebsites.net`).
  - Browser `GET /api/integrations/authorize` → **frontend** origin (`careeros-app.azurewebsites.net`), rewritten to the backend; this is where the session cookie lives.
- `azure_demo_cicd.py:validate()` checks only `FREE_DEMO`, `BILLING_ENABLED`, `DATABASE_URL` (and refuses to print settings). It does **not** verify connector-related vars.

**Required app settings (backend):**

| Variable | Required value | Purpose | Status |
|---|---|---|---|
| `FRONTEND_URL` | `https://careeros-app.azurewebsites.net` | Schema `authorizationUrl` + login `next` round-trip | UNVERIFIED (docs claim it is set to the current origin — `docs/deployment/AZURE_FREE_DEMO.md:67` — but this cannot be confirmed from the repo and the deploy script does not check it) |
| `CORS_ORIGINS` | include `https://careeros-app.azurewebsites.net` | Cookie-auth same-origin CSRF check (`deps.py:36`) and CORS | UNVERIFIED (same) |
| `FREE_DEMO` / `DATABASE_URL` / `JWT_SECRET_KEY` | existing demo values | Entrypoint guard, isolation, session signing | IMPLEMENTED (validated by deploy script) |

**Deployment risk R1:** if `FRONTEND_URL` is unset on the backend, `/gpt-schema.json` emits `authorizationUrl: http://localhost:3000/…`, and ChatGPT's pre-filled auth form points at localhost — sign-in breaks. No deployment change was made during this audit; this is listed as the top plan item.

## 8. Test coverage (Phase 3)

Executed: `pytest tests/test_gpt_oauth_flow.py tests/test_mcp_endpoint.py tests/test_integration_command_logs.py tests/test_free_demo_connector.py` — results in §9.

| Required scenario | Coverage | Evidence / gap |
|---|---|---|
| OAuth authorization and callback | IMPLEMENTED | `TestChatGPTAuthorizeFlow` (5 tests): browser 302 with code&state, space-delimited scopes, anonymous → login redirect, off-origin redirect_uri rejected, same-origin alternate path allowed |
| Authorization-code exchange | IMPLEMENTED | `TestChatGPTTokenExchange`: form-encoded, JSON, refresh round-trip |
| PKCE validation | **MISSING (tests)** / PARTIALLY IMPLEMENTED (code) | No test exercises `code_verifier`; implementation is currently a no-op (F1) |
| Scope validation | IMPLEMENTED | `test_tool_call_without_required_scope_is_rejected_and_logged`; MCP `tools/list` filtering + out-of-scope `tools/call` |
| Expired tokens | **MISSING** | No connector test mints an expired grant and asserts 401 |
| Revoked tokens / disconnect | **MISSING** | No test for `POST /integrations/revoke`, `/disconnect`, or use of a revoked token |
| Unauthorized access | IMPLEMENTED | Missing-Bearer 401 tests on GPT routes and MCP; demo-entrypoint bearer test |
| Cross-user data isolation | PARTIAL | Logs isolation tested; **no test** that user B's token cannot read user A's `resume_id`/`application_id` |
| Read vs write permissions | PARTIAL | Per-scope gate tested, but no read-scope-vs-write-tool matrix test; `jobs:write` unused by any tool |
| OpenAPI schema validity | IMPLEMENTED (basic) | `TestGPTSchema`: oauth2 flow declared, https Azure servers. No full OpenAPI-linter validation |
| MCP discovery and invocation | IMPLEMENTED | `test_mcp_endpoint.py` (7 tests): auth, `initialize`, public GET discovery, `tools/list` filtering, scope-gated `tools/call` with logging, unknown tool |
| Demo entrypoint parity | IMPLEMENTED | `test_free_demo_connector.py` (7 tests): client seeding, schema served, token endpoint validates, anonymous authorize redirect, shared-account block, bearer requirement, MCP discovery |

## 9. Phase 3 run results

- Connector suite (`test_gpt_oauth_flow.py` 15 + `test_mcp_endpoint.py` 7 + `test_integration_command_logs.py` 7 + `test_free_demo_connector.py` 7): **36 passed, 0 failed** (run at audit commit; mapping in §8). Earlier full-connector run including `test_free_demo.py`: 52 passed.
- Full repository suite (context, from the same commit): **1390 passed, 2 skipped**; ruff clean on all integration files.

## 10. Risks summary

| ID | Risk | Impact |
|---|---|---|
| R1 | `FRONTEND_URL` unset/wrong on Azure → schema advertises `localhost` authorize URL | ChatGPT sign-in broken in production |
| R2 | PKCE advertised but not verified (F1) | Authorization-code interception risk; false sense of security in docs/schema |
| R3 | Token-type confusion (F2) | Refresh token usable as access token (30-day effective access if leaked) |
| R4 | No expired/revoked/cross-user tool tests | Regressions in the most security-critical paths would go unnoticed |
| R5 | `jobs:write` declared but unused | Spec divergence; scope list drift |
| R6 | Command-log client attribution heuristic (F8) | Mis-attributed audit trail when both clients are connected |
| R7 | Live deploy of `f095808` not yet observable (`/gpt-schema.json` returned 403 at audit time) | Endpoints unverified against production environment |

## 11. Prioritized implementation plan (for approval — not started)

1. **P0 — Verify/set Azure app settings** `FRONTEND_URL=https://careeros-app.azurewebsites.net` and `CORS_ORIGINS` (include the frontend origin) on `careeros-api-nobi`; then confirm live `GET /gpt-schema.json` returns 200 with the correct `authorizationUrl`. Add these to `azure_demo_cicd.py:validate()` so the pipeline enforces them. *(Config-only; requires explicit approval since this audit forbade production config changes.)*
2. **P0 — Implement real PKCE (F1):** store `code_challenge`/`method` on the code grant row (small migration), verify `S256` in `exchange_pkce()`, reject plain/absent when the client requested PKCE.
3. **P1 — Token-type separation (F2):** add a `token_type` column (`code`/`access`/`refresh`) or split tables; make `validate_token()` accept only `access`, `exchange()` only unexpired `code`, `refresh()` only `refresh`.
4. **P1 — Fill test gaps (R4):** expired grant → 401; revoked grant → 401; `/disconnect` kills subsequent tool calls; cross-user `resume_id`/`application_id` → 404; read-scope-cannot-call-write-tool matrix.
5. **P2 — OAuth hardening:** reject empty `redirect_uri` on browser authorize (F4); validate `response_type == "code"` (F5); validate `redirect_uri` on exchange when supplied (F3); restrict `/revoke` to tokens owned by the session user (F6).
6. **P2 — Correctness:** pass the authenticated client name through the MCP/GPT call path instead of the "most recent grant" heuristic (F8); align tz-aware time handling (F7); drop or wire up `jobs:write` (R5).
7. **P3 — Nice-to-have:** Settings → Integrations UI (connection status via `GET /integrations/clients`, disconnect button, recent commands via `GET /integrations/logs`); schema snapshot test asserting the exported OpenAPI stays valid and in sync with `tools.py`.

---

*Audit conducted without modifying application code, production configuration, or authentication behavior. All evidence above is grounded in repository files at the stated commit or in executed test output.*
