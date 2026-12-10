# Connecting Claude (MCP connector) to CareerOS

Claude connects to CareerOS through a streamable HTTP MCP server at
`POST /integrations/mcp`. Every tool call is recorded per user in
`IntegrationCommandLog` with `client="claude"`.

## Prerequisites

- A CareerOS account with a **verified email**.
- Claude **Max/Pro/Team** plan (custom connectors require a paid plan) or
  Claude Desktop with connector support.

## Steps

1. In Claude: **Settings → Connectors → Add custom connector**.
2. Set the remote MCP server URL to:

   ```
   https://careeros-api-nobi-btamg4h3eegbb8cx.indiasouthcentral-01.azurewebsites.net/integrations/mcp
   ```

   (use the exact Azure API origin from `docs/deployment/AZURE_FREE_DEMO.md`).
3. Authentication: the server requires a CareerOS **OAuth access token** as
   `Authorization: Bearer <token>` on every JSON-RPC call. Obtain it with the
   same authorization-code + PKCE flow documented in
   `CHATGPT_CONNECTOR.md` (client id `claude`, redirect URI
   `https://claude.ai/api/mcp/auth/callback`).
4. Once connected, Claude can discover tools via `tools/list` (filtered to
   granted scopes) and invoke them via `tools/call`.

## Protocol surface

| JSON-RPC method | Auth | Behavior |
|---|---|---|
| `initialize` | Bearer | Returns server info (`careeros`, protocol `2024-11-05`). |
| `tools/list` | Bearer | Lists only tools whose scope is in the grant. |
| `tools/call` | Bearer | Enforces the tool's scope, runs it, logs the command (success or error). |
| *(GET)* `/integrations/mcp` | none | Public discovery handshake (server info). |

Errors use JSON-RPC codes: `-32700` parse, `-32600` invalid request (incl.
missing/invalid Bearer token), `-32601` unknown method/tool, `-32602` invalid
params or insufficient scope.

## Every command is logged

`tools/call` writes an `IntegrationCommandLog` row: user id, client `claude`,
tool name, sanitized arguments, result summary, status, duration. Query via
`GET /integrations/logs?client=claude` (owner-only).

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `-32600` "Missing Bearer token" | The connector is not sending the OAuth token — reconnect and complete sign-in. |
| `-32600` "Access token is invalid or expired" | Token expired (1 h lifetime) — refresh via `POST /integrations/token` (`grant_type=refresh_token`) or reconnect. |
| `-32602` "Insufficient scope: ..." | The grant doesn't include the tool's scope — reconnect and approve all scopes. |
| `404` on the MCP URL | Wrong origin or the route prefix changed — verify against `/integrations/mcp` on the API origin. |
