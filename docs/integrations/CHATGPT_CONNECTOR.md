# Connecting ChatGPT (Custom GPT Actions) to CareerOS

ChatGPT controls your CareerOS profile through an OpenAPI schema served by the
platform. Every command is recorded per user in `IntegrationCommandLog`.

## Prerequisites

- A CareerOS account with a **verified email** (the OAuth authorize step
  rejects unverified accounts with 403).
- A **Custom GPT** you own (GPT Builder → Create → Actions).

## Steps

1. Open the GPT Builder → **Configure → Actions → Create new action**.
2. Under **Schema**, paste the URL of the public schema:

   ```
   https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net/gpt-schema.json
   ```

   (or import the JSON directly).
3. Under **Authentication**, choose **OAuth**. ChatGPT pre-fills most fields
   from the schema's `oauth2` security scheme. If a field is blank, use:

   | Field | Value |
   |---|---|
   | Auth Type | OAuth |
   | Authorization URL | `https://<FRONTEND_HOST>/api/integrations/authorize` |
   | Token URL | `https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net/integrations/token` |
   | Scope | `jobs:read,applications:read,applications:write,ats:scan,documents:generate,digest:read,digest:write,outreach:write` |
   | Client ID | `chatgpt` |
   | Client Secret | *(leave blank — PKCE public client)* |
   | Token exchange method | **Authorization code** + **PKCE** |

4. Save the GPT, then in a new chat click **Sign in with CareerOS** (or ask the
   GPT to run a tool — it triggers the OAuth flow).

## What the user sees during sign-in

1. ChatGPT opens the authorization URL in the browser.
2. The API sees no session cookie (the cookie lives on the frontend origin),
   so it **302-redirects to the frontend login page** with a `next` param.
3. After signing in, the login page does a full-page load back to
   `/api/integrations/authorize?...`, which now has a session.
4. The API **302-redirects to ChatGPT's callback**
   (`https://chatgpt.com/aip/<gpt-id>/oauth/callback?code=...&state=...`).
5. ChatGPT exchanges the code (form-encoded, with `code_verifier`) at the
   token URL and stores the access token. Subsequent tool calls send it as
   `Authorization: Bearer <token>`.

## How the OAuth pieces fit together

- `authorization_code` + **PKCE (S256)** — the seeded `chatgpt` client is a
  public client; no client secret is required. PKCE is **enforced**: the
  authorize endpoint requires a well-formed `code_challenge` with
  `code_challenge_method=S256`, and the token endpoint requires a matching
  `code_verifier` (codes are single-use and burned on failed verification).
- **Redirect URI rule** — must be exact-match or the *same https origin* as
  the registered redirect URI. ChatGPT's callback path contains the GPT id
  (`/aip/<id>/oauth/callback`) and can't be pre-registered, so same-origin
  acceptance is required. Off-origin URIs are rejected with 400.
- **Scopes** — accepted space- or comma-delimited (RFC 6749 uses spaces).
  The grant records the intersection of the client's registered scopes and
  the requested scopes, comma-delimited.
- **Token endpoint** — accepts `application/x-www-form-urlencoded`
  (ChatGPT's OAuth client) and `application/json`. Supports
  `authorization_code` and `refresh_token` grants.
- **Revoking** — `POST /integrations/disconnect?client_id=chatgpt` (or the
  platform's integrations settings) immediately invalidates all grants for
  that connector; the user can also revoke from ChatGPT's connector settings.

## Every command is logged

Each tool call writes an `IntegrationCommandLog` row: user id, client
(`chatgpt`), tool name, sanitized args (sensitive fields truncated), result
summary, status, duration. Query via `GET /integrations/logs` (owner-only).

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| 400 `invalid_request` on authorize | `redirect_uri` origin doesn't match the registered one (must be https + chatgpt.com origin). |
| 403 "Email not verified" | Verify the email from the CareerOS app, then retry. |
| Login succeeds but lands on `/career-home` | The `next` param was missing/not honored — ensure the frontend build includes the login `next` redirect and the Authorization URL points at the **frontend** `/api/integrations/authorize`, not the API host. |
| 401 on tool calls | Access token expired and refresh failed — reconnect the action in the GPT Builder. |
| 403 on a tool | The grant's scopes don't include the tool's `x-required-scope`. Reconnect and approve all scopes. |
