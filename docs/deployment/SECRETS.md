# Secrets Management (DEP-010)

> Choice: **AWS SSM Parameter Store (`SecureString`)** primary, host env-file fallback.
> Rationale: smallest managed option with encryption at rest, IAM-scoped reads, version history, and no extra service to run. Secrets Manager rotation automation is deferred — manual rotation (below) is fine for beta scale.
> Zero secret values in git, logs, backups, or chat. Ever.

## Layout

- Prefix: `/careeros/prod/<KEY>` and `/careeros/staging/<KEY>` (one param per env var, `SecureString`, KMS key `<careeros-ssm-kms-key-id>`).
- Managed keys (mirror `CONFIG_MATRIX.md` ✅ rows): `POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, `SECRET_KEY`, `OPENROUTER_API_KEY`, `LLM_API_KEY`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_ACCOUNT_ID`, `R2_BUCKET_NAME`, `GOOGLE_CLIENT_SECRET`, `TELEGRAM_BOT_TOKEN`, `APIFY_TOKEN`, `SENTRY_DSN`, `SMTP_PASSWORD`.
- Non-secret config (`ENVIRONMENT`, `CORS_ORIGINS`, `LLM_PROVIDER`, …) may live as plain env or `String` params — still under the same prefix for one fetch path.

## Instance access

Attach `docs/deployment/ssm-iam-policy.json` (least privilege: read own prefixes + decrypt own KMS key; writes/admin denied) to the EC2 instance role. Replace `<careeros-ssm-kms-key-id>` with the real key ID.

## Fetch (host)

```bash
# names only — safe to paste into tickets
./scripts/fetch_ssm_params.sh --env prod --dry-run
# real fetch (0600, owned by invoking sudo user)
sudo ./scripts/fetch_ssm_params.sh --env prod --out /etc/careeros/.env.prod
# compose reads it via env_file (see deploy workflow); verify perms:
stat -c '%a %U %n' /etc/careeros/.env.prod  # expect: 600 <deploy-user>
```

## Fallback (no SSM)

If SSM is unavailable, place the same `KEY=value` lines in `/etc/careeros/.env.prod` by hand (0600, deploy-user owned), never commit, exclude from plaintext backups. Document the exception in the go-live ledger with an expiry date.

## GitHub Actions secrets (deploy workflow only)

| GH secret | Purpose | Never… |
|---|---|---|
| `AWS_ROLE_TO_ASSUME` | OIDC role for SSM send-command | …use long-lived access keys |
| `AWS_REGION` | target region | — |
| `SSM_INSTANCE_ID` | prod host instance ID | …hardcode in repo (use env) |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | deploy notifications | …reuse prod app token for CI-only pings (dedicated alerts bot preferred) |

Prefer OIDC (`aws-actions/configure-aws-credentials` with `role-to-assume`) over IAM user keys. No prod app secrets live in GH — the host pulls them from SSM itself.

## Rotation

Per `docs/security/SECRET_ROTATION.md`: generate → `aws ssm put-parameter --name /careeros/prod/<KEY> --value '<new>' --type SecureString --overwrite` (from an admin workstation, value never logged) → re-fetch on host → restart → smoke → revoke old at provider. Emergency leak = revoke at provider FIRST, then replace.
