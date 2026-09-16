# Secret Rotation — Procedure (no secret values in this file)

> Policy: production secrets live in SSM Parameter Store (`/careeros/prod/*`, `SecureString`) or host `/etc/careeros/.env.prod` (0600). Never committed, never logged, never pasted into docs/chat.

## Scope

`POSTGRES_PASSWORD, JWT_SECRET_KEY, SECRET_KEY, OPENROUTER_API_KEY / LLM_API_KEY, R2_ACCESS_KEY_ID / R2_SECRET_ACCESS_KEY, GOOGLE_CLIENT_SECRET, TELEGRAM_BOT_TOKEN, SENTRY_DSN (if sensitive), APIFY_TOKEN`.

## Historical review (pre-production gate)

1. `gitleaks detect --source . --config .gitleaks.toml` + `git log -p --all -S '<token-prefix>'` for previously flagged findings.
2. Any token ever committed or pasted externally = revoked + regenerated, regardless of "probably unused".
3. Verify `.pre-commit-config.yaml` gitleaks hook installed (`pre-commit install`) on all operator machines.
4. Record completion dates + scope below (never values):

| Date | Scope rotated | Reason | Operator |
|---|---|---|---|
| _YYYY-MM-DD_ | _e.g. Telegram bot token_ | _suspected exposure / routine_ | _name_ |

## Rotation procedure

1. Generate new value (e.g. `python -c "import secrets;print(secrets.token_urlsafe(48))"` for keys; provider dashboards for OAuth/Telegram/R2/LLM).
2. SSM: `aws ssm put-parameter --name /careeros/prod/<KEY> --value '<new>' --type SecureString --overwrite`. Host-file: update `/etc/careeros/.env.prod`, keep `0600`.
3. Restart affected services (`up -d web scheduler bot`), verify `/ready` + login/smoke.
4. Revoke old value at provider (Telegram BotFather `/revoke`, Cloudflare R2 key delete, OpenRouter key delete, Google secret rotate) only AFTER new value verified live.
5. Update backup exclusion (env file never in plaintext backups) + log date above.

## Emergency (suspected leak)

Revoke at provider FIRST, then inject replacement, restart, verify, then investigate history (`git log`, access logs, R2 audit). Treat as P0; production stays NO-GO until rotation + verification recorded.
