# Anthropic Claude Connectors Directory — Readiness Audit

**Repository:** https://github.com/Nobi004/Job_apply_agent (private)
**Live MCP endpoint:** `https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net/integrations/mcp`
**Audit date:** 2026-11-01 · **Audit type:** read-only (no code changed, no deploy, nothing invented)

**References used:**
- Anthropic Software Directory Policy (§5 "Additional Requirements for MCP Servers")
- Claude developer docs: connector submission requirements, pre-submission/review checklist
- RFC 6749 / 7636 / 7009 / 8414 / 9728, MCP spec revisions `2024-11-05` … `2025-06-18`

**Verification method:** source review (`src/integrations/*`, `src/api/routes/integrations.py`,
`src/api/free_demo.py`) plus **live probes** of the deployed endpoint (JSON-RPC calls,
OAuth discovery paths, CORS preflight, error surfaces). No credentials were used or exposed.

---

## Executive summary

CareerOS has a solid foundation — real S256 PKCE (enforced and live-verified), per-user
command logging, scope-gated tools, and data isolation in the service layer. However, the
server **would not pass Anthropic review today**. Three blocker classes:

1. **MCP protocol compliance gaps** — tools advertise `input_schema` (snake_case) instead of
   the spec's `inputSchema`, tools carry **no `title`/`readOnlyHint`/`destructiveHint`
   annotations** (an explicit, portal-visible rejection trigger), the server pins protocol
   `2024-11-05` without negotiation, auth failures return HTTP 200 instead of 401 +
   `WWW-Authenticate`, and tool-execution failures are returned as JSON-RPC protocol errors
   instead of `isError: true` tool results.
2. **OAuth discovery is absent and actively blocked** — no `/.well-known/oauth-protected-resource`
   (RFC 9728) or AS metadata; on the deployed free-demo these paths return **403** from the
   demo catch-all middleware. Claude's MCP OAuth client cannot complete automated sign-in
   without them, and the documented manual-token workaround is not something Claude's
   connector UI offers end users.
3. **Directory listing materials are missing** — no public privacy policy, no ToS, no
   support/security contact, no publicly reachable documentation (repo is private), and no
   reviewer test account that can complete OAuth (the seeded `demo@example.com` account is
   deliberately blocked from `/authorize`).

**Verdict: NOT READY — submit only after P0 remediation.** This audit does not claim, and
no step here implies, any Anthropic approval.

---

## 1. MCP compatibility

| Check | Status | Evidence |
|---|---|---|
| Remote, reachable over HTTPS | **IMPLEMENTED** | Live endpoint served over HTTPS with HSTS, HSTS/clickjacking/security headers present (probe). |
| Streamable HTTP transport (POST JSON-RPC) | **PARTIALLY IMPLEMENTED** | `POST /integrations/mcp` works and answers `application/json` (live probe). But: no SSE fallback, no `Mcp-Session-Id` handling, and `DELETE /mcp` (session termination, spec-optional) returns **403** from the demo catch-all rather than 405/200. `GET` returns an initialize payload without auth — a non-standard "discovery" shortcut (docs call it public handshake). |
| `initialize` | **PARTIALLY IMPLEMENTED** | Returns `serverInfo` + `capabilities.tools`, but hardcodes `protocolVersion: "2024-11-05"` and **ignores the client's requested version**. Per spec the server should answer with a version it supports relative to the request; a modern Claude client asking for `2025-06-18` may be required to disconnect. Live probe: request for `2025-06-18` was answered `2024-11-05`. |
| `tools/list` | **PARTIALLY IMPLEMENTED** | Works, filtered by granted scopes (good). But output uses **`input_schema`** (snake_case) — the MCP `Tool` type requires **`inputSchema`**. Clients that strictly parse will see tools with no usable parameter schema. A non-standard `scope` field is also emitted (extra fields are tolerated, low risk). |
| `tools/call` | **PARTIALLY IMPLEMENTED** | Auth + scope gate + command logging all work. Spec deviation: tool-execution errors (`IntegrationServiceError`, any exception) are returned as **JSON-RPC protocol errors** (`-32602`/`-32603`); the MCP spec requires execution failures in the result as `{"content":[...],"isError":true}`. Success results are `str(python_dict)` — a Python repr, not JSON: wasteful and hard for the model to parse (see token efficiency). |
| Protocol version currency | **PARTIALLY IMPLEMENTED** | Pinned to `2024-11-05`; current stable is `2025-06-18` (auth spec `2025-03-26`). Old version is still the most compatible floor but should be negotiated, not pinned. |
| Tool naming | **IMPLEMENTED** | 11 tools, all ≤ 64 chars (longest: `scan_library_resume`, 19). No catch-all `api_request` tool — read and write operations are split into purpose-built tools (matches review criteria). |
| Tool descriptions | **PARTIALLY IMPLEMENTED** | Descriptions are accurate and free of prompt-injection patterns (verified all 11). They are thin on *when to invoke* (e.g. `get_digest`: "Get the latest completed job-search digest" — no mention that it requires a prior completed search run). |
| Annotations (`title`, `readOnlyHint`, `destructiveHint`) | **MISSING** | `ToolDef.to_dict()` (`src/integrations/tools.py`) emits only `name/description/scope/input_schema`. No `annotations` block at all. The submission portal explicitly flags tools missing these — this alone fails the "Tools" step of the portal. |
| Error handling quality | **PARTIALLY IMPLEMENTED** | Good: specific messages ("code_verifier is malformed (RFC 7636: …)", "Insufficient scope: X", unknown tool/method with JSON-RPC codes) — live-verified. Bad: bare `except Exception` returns `str(e)` to the caller, which can leak internals; and auth failures as HTTP 200 JSON-RPC errors (below) are not what MCP clients expect. |
| Auth failure surface | **MISSING (spec)** | Live probe: unauthenticated `tools/list` → **HTTP 200** + JSON-RPC `-32600`. MCP authorization spec requires **HTTP 401** with a `WWW-Authenticate` header pointing at protected-resource metadata. No `WWW-Authenticate` on any surface (live-verified). This is the mechanism Claude uses to launch sign-in. |
| Token efficiency | **PARTIALLY IMPLEMENTED** | Logging truncates arguments to 2 000 chars and summarizes results to 200 (`services.py::_truncate_json`/`_summarize_result`) — good for the audit trail. But the *tool response* itself is unbounded: `get_applications` has no limit parameter, `search_jobs` caps at 50, and responses are Python-repr strings rather than compact JSON. Directory policy asks for response size roughly commensurate with the task and options to exclude unnecessary text. |

**MCP verdict: PARTIALLY IMPLEMENTED — several spec deviations are hard blockers.**

## 2. OAuth security

| Check | Status | Evidence |
|---|---|---|
| Authorization endpoint | **IMPLEMENTED** | `GET /integrations/authorize` — live: unauthenticated browser → **302** to frontend login with `next` return (verified). Email-verified gate enforced (403 otherwise). |
| Token endpoint | **IMPLEMENTED** | `POST /integrations/token` — accepts form-encoded and JSON; live: missing verifier → 400 `invalid_request`; bogus code → 400 `invalid_grant`; malformed verifier → 400 `invalid_request` (all verified 2026-11-01). |
| S256 PKCE | **IMPLEMENTED** | Mandatory, S256-only, constant-time compare, single-use codes burned on failure, no non-PKCE fallback (`oauth.py`, commit `4d72af3`); 13 enforcement tests + live smoke all green. |
| Refresh + rotation | **IMPLEMENTED** | `refresh()` revokes the presented token and issues a new access+refresh pair. Gap: no refresh-family reuse detection (a replayed rotated token simply fails; no family invalidation) — acceptable, noted. |
| Token-type separation | **PARTIALLY IMPLEMENTED** | Known audit finding **F2** (unresolved, P1): codes/access/refresh share `oauth_grants` with no type discriminator, so a leaked refresh token also passes `validate_token()` as an access token (30-day effective access). Directory reviewers probing token handling could reasonably flag this. |
| Revocation / disconnect | **PARTIALLY IMPLEMENTED** | `POST /integrations/revoke` and `/integrations/disconnect` exist and work for session-authenticated users. Gap **F6**: `/revoke` requires a *user session* bearer and does not bind the revoked token to that user; RFC 7009 clients (including Claude's automatic revocation call) authenticate with the *client*, not a user session — so Claude-initiated revocation would get 401 and fail to disconnect server-side. |
| Client registration compatibility with Claude | **PARTIALLY IMPLEMENTED** | Fixed seeded clients (`claude` → `https://claude.ai/api/mcp/auth/callback`, public client, no secret) — compatible with Anthropic-held or manually entered public-client credentials. **No** dynamic client registration (RFC 7591) and **no** AS metadata (`/.well-known/oauth-authorization-server`, live → 403). Works only if the directory portal is fed client details by hand; automated discovery does not. |
| Redirect URI validation | **IMPLEMENTED (gap noted)** | Same-https-origin rule with exact-match preference (`_redirect_uri_allowed`); live redirect honored the registered origin. Known gaps **F3** (no `redirect_uri` re-check at exchange) and **F4** (empty `redirect_uri` accepted) — both low, mitigated by hashed single-use codes. |
| User consent | **PARTIALLY IMPLEMENTED** | Login is the only consent: `authorize()` immediately issues a code, and an **empty scope request silently grants all nine scopes** (`_verify_scope`). No page shows the user what the connector will be able to do. Directory policy emphasizes user consent and minimal data collection. |
| Per-user scope enforcement | **IMPLEMENTED** | `tools/list` filters by grant; `tools/call` rejects ungranted scopes with a specific error; rejected attempts are logged. |
| Data isolation | **IMPLEMENTED** | Every service function takes `user_id` from the *token* (never from arguments) and filters by it (`services.py` — `Resume.user_id`, `repo.get_by_id(application_id, user_id=user_id)`, etc.). Cross-user access yields not-found, not another user's data. |
| HTTPS certificates | **IMPLEMENTED** | Azure-managed TLS from a recognized CA (required by Directory Policy §5.D). |

**OAuth verdict: PARTIALLY IMPLEMENTED — strong PKCE core; discovery, consent, and
client-authenticated revocation gaps block Claude-native sign-in and review.**

## 3. Directory requirements

| Requirement | Status | Evidence |
|---|---|---|
| Public privacy policy | **MISSING** | No privacy policy in repo, frontend, or README (searched `*.md`, `frontend/src`, `frontend/public`). No URL exists — none can be listed without inventing one. |
| Terms of service | **MISSING** | Nothing found. |
| Verified support contact | **MISSING** | No support address/channel anywhere in the repo or deployed app. |
| Security contact | **MISSING** | `docs/security/SECRET_ROTATION.md` covers key rotation procedures only — no reporting channel (no `security@`, `mailto:`, or advisory policy). Directory Policy §3.B requires one. |
| Product documentation | **PARTIALLY IMPLEMENTED** | Good internal docs exist (`docs/integrations/CHATGPT_CONNECTOR.md`, `CLAUDE_CONNECTOR.md`, deployment docs) but the **repo is private (404 unauthenticated)** and the deployed app exposes no docs page. The portal needs a documentation URL; Anthropic accepts private sharing during review, but a public URL is required by publish date. |
| Troubleshooting guide | **IMPLEMENTED (private)** | `CLAUDE_CONNECTOR.md` §Troubleshooting maps each JSON-RPC error to a fix — accurate against the live error strings. Same visibility caveat as above. |
| Standard testing account with sample data | **MISSING** | The seeded `demo@example.com` has representative fictional data but is **deliberately blocked from OAuth authorize** by the demo policy middleware (read-only shared account; covered by tests). Reviewers need an account that can *complete sign-in and run every tool*. No such populated account is documented or provisioned. |
| ≥ 3 working example prompts | **MISSING** | None in the repo or docs. Drafts are included in §5 of this report — they must be tested live in Claude before submission. |
| API ownership (§3.F) | **IMPLEMENTED** | The MCP server calls CareerOS's own first-party API on the same origin; all data is first-party. |
| No unsupported use cases | **IMPLEMENTED** | No money/crypto transfer, no AI media generation. Career workflows are not high-risk under the Usage Policy. |
| Icon | **IMPLEMENTED (asset only)** | `frontend/public/brand/careeros-mark.png` exists; needs to be hosted/reachable for the listing. Carousel screenshots are **not required** (connector, not an MCP App with interactive UI). |

**Directory-requirements verdict: MISSING — five listing-critical items have no artifact today.**

## 4. Product and UX review (per tool)

Annotations are absent for **all** tools (see §1), so read/write classification below is the
*assessment of what should be declared*, not what the server sends.

| Tool | Purpose clarity | Should be annotated | Notes |
|---|---|---|---|
| `search_jobs` | Good | `readOnlyHint: false` | **Side effect:** persists a `SearchRun` row — must **not** be declared read-only. |
| `scan_resume` | Good | `readOnlyHint: true` | Stateless analysis of caller-provided text. |
| `scan_library_resume` | Adequate | `readOnlyHint: true` | Reads a stored resume; ID is ownership-checked. |
| `get_applications` | Good | `readOnlyHint: true` | No limit parameter — unbounded response (token-efficiency gap). |
| `create_application` | Good | `destructiveHint: false` + write | Creates one tracking record; idempotency guard exists (duplicate job → friendly message). |
| `generate_resume` | Adequate | write, non-destructive | Output path returned; description doesn't say the resume must already exist or be supplied. |
| `generate_cover_letter` | Adequate | write, non-destructive | `engine` parameter unvalidated (accepts anything; defaults to template). |
| `get_digest` | Thin | `readOnlyHint: true` | Requires a prior completed search run — the "no runs yet" message is clear, but the description never says so. |
| `send_digest` | Adequate | **`destructiveHint: true`** | **Externally visible side effect** (sends to the user's connected channel, e.g. Telegram). Must always prompt for confirmation — today nothing signals that. |
| `add_contact` | Good | write, non-destructive | |
| `add_followup` | Good | write, non-destructive | `contact_id` ownership enforced by service layer. |

**Destructive-operation safety:** no tool deletes data, which keeps risk low. The one
externally-visible action (`send_digest`) and the record-creating actions rely entirely on
Claude's per-tool permission prompt — which only works correctly once `destructiveHint`
metadata exists. There is no in-product confirmation step.

**Product verdict: PARTIALLY IMPLEMENTED — sound tool design, but the metadata that makes
Claude's permission model work is entirely missing, and two descriptions understate side effects.**

---

## 5. Submission package (draft)

### 5.1 Status roll-up

| Area | Verdict |
|---|---|
| MCP transport & methods | PARTIALLY IMPLEMENTED |
| MCP annotations & schema compliance | **MISSING** (blocker) |
| MCP error handling & token efficiency | PARTIALLY IMPLEMENTED |
| OAuth core (PKCE, codes, tokens, scopes, isolation) | IMPLEMENTED |
| OAuth discovery & Claude-native sign-in | **MISSING** (blocker) |
| OAuth consent, revocation, token types | PARTIALLY IMPLEMENTED |
| Privacy policy / ToS / contacts | **MISSING** (blocker) |
| Public documentation & troubleshooting | PARTIALLY IMPLEMENTED (private repo) |
| Reviewer test account | **MISSING** (blocker) |
| Example prompts | **MISSING** (drafts below, untested in Claude) |
| Icon / screenshots | IMPLEMENTED (icon asset; screenshots N/A for connectors) |

### 5.2 Prioritized remediation plan

**P0 — required before the portal's Tools/Connection steps can pass**

1. **Add MCP annotations + `inputSchema`** to `tools.py::to_dict()`: rename key to
   `inputSchema`; add `title` per tool; add `annotations` with `readOnlyHint`/`destructiveHint`
   per the table in §4 (`send_digest` → `destructiveHint: true`; `search_jobs` → read-only false).
2. **Implement MCP-standard auth failure**: unauthenticated requests → HTTP **401** with
   `WWW-Authenticate: Bearer resource_metadata="…/.well-known/oauth-protected-resource/integrations/mcp"`.
3. **Serve RFC 9728 protected-resource metadata + RFC 8414 AS metadata** (authorize/token/
   revocation URLs, S256 support, public client) — and **allowlist `/.well-known/*` and
   `DELETE /mcp` in the free-demo middleware** (they currently 403).
4. **Protocol negotiation**: echo a mutually supported `protocolVersion` (floor `2024-11-05`,
   prefer `2025-06-18`) instead of pinning.
5. **Tool-execution errors → `isError: true` results**; keep JSON-RPC errors for protocol-level
   failures only. Stop returning raw `str(e)` for unexpected exceptions.
6. **Publish the listing materials**: privacy policy (collection: resumes, job applications,
   contacts, search history; storage: Azure SQLite/Postgres; no third-party sale; retention;
   contact), ToS, support + security contacts, and a public documentation URL (public docs
   repo, docs site, or help-center article). *None of these exist today; they must be authored
   by the business — this audit cannot invent them.*
7. **Provision a reviewer test account**: a personal (non-demo) account, email-verified, with
   representative data (profile, 2–3 resumes, 3–5 applications across statuses, one completed
   search run + digest, 1–2 contacts + follow-ups, Telegram config or documented no-op), plus
   written connect steps in the portal's Test & launch field.

**P1 — required for a credible, reviewable listing**

8. Resolve token-type separation (F2): add `token_type` (`code`/`access`/`refresh`) and gate
   `validate_token`/`exchange`/`refresh` accordingly.
9. Client-authenticated revocation (RFC 7009) so Claude's disconnect works without a user
   session; bind token ownership on `/revoke` (F6).
10. Explicit consent: reject empty-scope authorize requests (or render a consent page listing
    the nine scopes); validate `response_type=code` on browser flows (F5).
11. Token efficiency: compact JSON tool results (not `str(dict)`), `limit` on
    `get_applications`, default caps documented in descriptions.
12. Strengthen descriptions per §4 (when-to-invoke, side effects, prerequisites).

**P2 — hardening**

13. Refresh-token family reuse detection; `redirect_uri` binding at exchange (F3); reject
    empty `redirect_uri` on browser flows (F4); client attribution (F8); naive/aware datetime
    cleanup (F7, PostgreSQL readiness); optional SSE transport; rate limiting evidence for
    the MCP surface; dynamic client registration only if Claude's flow needs it.

### 5.3 Draft listing content

- **Product name:** CareerOS
- **One-liner (≤ 200 chars):** "Your AI job-search copilot: search matched jobs, scan resumes for ATS fit, track applications, generate tailored resumes and cover letters, and manage networking follow-ups."
- **Description (draft, ≤ 2 000 chars):** CareerOS connects Claude to your CareerOS account — an AI-assisted job-search platform. With your permission, Claude can: search your personalized job matches and summarize them; score a resume against a job description for ATS compatibility with concrete improvement suggestions; list and track your job applications by status; generate a tailored resume and cover letter for a specific application; retrieve and send your latest job-search digest to your connected channel; and maintain your networking CRM (contacts and scheduled follow-ups). Every tool acts only on your own account: access is via OAuth 2.0 with PKCE, scoped consent, and every command is recorded in your personal audit log. Read-only tools (resume scans, application lists, digests) run without confirmation; actions that create records or send messages always ask first. *(Capability statements limited to the 11 implemented tools; no unimplemented features are claimed.)*
- **Category (draft):** Productivity / Business — job-search and career workflow assistant.
- **Use cases (draft):** (1) "Scan my resume against this job description and tell me what to fix"; (2) "Show my interview-stage applications and draft a follow-up plan"; (3) "Generate a tailored resume and cover letter for application #12"; (4) "What's in my latest job-search digest, and send it to my Telegram."
- **MCP endpoint:** `https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net/integrations/mcp`
- **Documentation URL:** **MISSING — must be created before submission.**
- **Privacy policy URL:** **MISSING — must be created before submission.**
- **Support contact:** **MISSING — must be provided by the business.**
- **Authentication description (draft):** OAuth 2.0 authorization-code flow with mandatory S256 PKCE. Public client (no client secret). Users sign in with their CareerOS account (email-verified personal accounts; the shared demo account is not permitted to authorize connectors). Scopes: `jobs:read`, `jobs:write`, `ats:scan`, `applications:read`, `applications:write`, `documents:generate`, `digest:read`, `digest:write`, `outreach:write`. Access tokens: 1 h; refresh tokens: 30 days with rotation. Requires "Authentication requirement: Required". *(Note: this flow becomes Claude-usable only after P0 items 2–3.)*
- **Three example prompts (drafted from implemented tools — MUST be tested live in Claude before submission):**
  1. *"Using CareerOS, search my matched jobs for 'Python backend engineer' and summarize the top 5."* (exercises `search_jobs`, `digest:read`/`jobs:read`)
  2. *"Scan my stored resume #1 against this job description and give me the ATS score with the three most important fixes."* (exercises `scan_library_resume`)
  3. *"List my applications in interview stage, then generate a tailored cover letter for application #3 using resume #1."* (exercises `get_applications` + `generate_cover_letter`)
- **Testing-account requirements:** reviewer credentials for a fully populated personal
  account (see P0 item 7), entered in the portal's Test & launch step and visible only to
  reviewers. Include the CareerOS base URL, sign-in method, and the note that the shared
  `demo@example.com` account cannot authorize connectors.
- **Screenshots/evidence:** not required for a connector listing (no MCP App carousel).
  Icon: `careeros-mark.png` (host it at a public HTTPS URL for the listing). Evidence to
  have ready: MCP Inspector transcripts of `initialize`/`tools/list`/every `tools/call`
  with a reviewer-grade account, and the seven compliance acknowledgments checklist.

### 5.4 Explicit non-claims

- This audit is read-only; **no application code was modified and nothing was deployed**.
- No privacy policy, terms, contact address, or documentation URL was invented — every
  "MISSING" above means no artifact exists in the repository or on the deployed app.
- **No Anthropic approval, verification, or review outcome is claimed or implied.**
- The MCP endpoint's behavior was verified live on 2026-11-01; the OAuth sign-in flow was
  *not* exercised with real credentials end-to-end inside Claude (impossible without a
  populated reviewer account — itself a P0 item).
