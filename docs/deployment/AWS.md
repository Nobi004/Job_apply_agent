# AWS Deployment — Backend Compute (DEP-005/006)

## 1. Selected architecture

- **Instance:** EC2 `t3.small` (2 vCPU / 2 GB), Ubuntu 22.04 LTS, 30 GB gp3. Fallback: `t3.micro` if cost-constrained, or Lightsail 2 GB bundle if operator prefers flat pricing. Choice rationale: cheapest standard Docker-Compose-capable host with headroom for PG + Redis + web + scheduler + bot; no managed services needed for controlled beta.
- **Access:** SSM Session Manager primary (no open port 22). If SSH required: key-only, `PasswordAuthentication no`, restricted SG to operator IPs.
- **Reverse proxy:** Caddy (auto-TLS, 5-line Caddyfile) fronting `web:8000`. Chosen over Nginx/Traefik for minimal ops. Cloudflare TLS mode `Full (strict)` to Caddy origin cert.

```caddyfile
api.domain.com {
    reverse_proxy 127.0.0.1:8000
    encode gzip
    log { output stdout; format json }
}
```

## 2. Security groups

| Direction | Port | Source | Purpose |
|---|---|---|---|
| In | 80 | 0.0.0.0/0 | ACME redirect → 443 |
| In | 443 | 0.0.0.0/0 (or Cloudflare IP ranges) | API via Cloudflare |
| In | 22 | operator IPs only, else closed | emergency SSH |
| Out | 443 | 0.0.0.0/0 | OpenRouter/Google/Telegram/R2 |
| Out | 80 | 0.0.0.0/0 | apt/CRL |
| — | 5432/6379/8000 | no ingress | PG/Redis/app private |

UFW (defense in depth, deny incoming default, allow 80/443/22-restricted) mirrors SG.

## 3. Production Compose topology

Base `docker-compose.yml` + overlay `docker-compose.prod.yml` (to be added in DEP-006):

- Keeps: `postgres`, `redis`, `web`, `scheduler`, `bot` + `frontend` in beta (Docker standalone behind proxy; removal gated on Workers migration per `CLOUDFLARE.md` §1).
- Overrides: `ENVIRONMENT=production`, `CORS_ORIGINS=https://domain.com,https://www.domain.com,https://app.domain.com`, `FRONTEND_URL=https://app.domain.com`, `DATABASE_URL/REDIS_URL` internal, image pins by digest/SHA, `restart: unless-stopped`.
- Invariant guard: scheduler + bot `scale=1`; deploy script asserts `docker compose config | grep -c scheduler` topology and CI check fails if `replicas > 1` or `--scale scheduler` used.
- Migration race: `entrypoint.sh` runs `alembic upgrade head` — prod deploy runs a dedicated one-shot migrator (`docker compose run --rm web alembic upgrade head && alembic current`) BEFORE starting long-lived services, and long-lived `web` keeps entrypoint as safety net. Never run two migrators concurrently.

## 4. Volumes / persistence

- `postgres-data:/var/lib/postgresql/data` (PG), `app-data:/app/data` (legacy local files pre-R2; retained as staging area + backup source until R2 cutover).
- `read_only:true`, `no-new-privileges`, `cap_drop:ALL`, `tmpfs /tmp`, log `max-size 10m / max-file 3` (already in base compose — preserved).
- Free-space gate pre-deploy: `df -h /` ≥ 20% free and `docker system df` reviewed; deploy aborts otherwise.

## 5. System startup / hardening

- systemd `careeros-compose.service`: `Requires=docker.service`, `After=docker.service`, working dir `/opt/careeros`, `up -d` on boot, `Restart=always`. `scripts/bootstrap_aws_host.sh` (DEP-005) installs Docker/Compose, deploy user, dirs, logrotate, unattended-upgrades, chrony, UFW prereqs. Idempotent.
- Hardening checklist: auto-updates on, `debian` non-root deploy user in `docker` group, SSH key-only or disabled, Docker socket `660 root:docker`, logrotate for `/var/lib/docker/containers/*`, disk alert cron (`df` + `docker system df` → Telegram/CloudWatch), NTP via chrony/timesyncd.

## 6. Deploy / rollback (backend)

Preferred: GitHub Actions + SSM Run Command (no long-lived SSH keys). Fallback GH+SSH documented in runbook.

```text
backup (pg_dump → R2) → fetch release (image SHA) → one-shot alembic upgrade head
→ verify current==head → restart web/scheduler/bot → /health + /ready → smoke → notify
```

Rollback: previous image tag/SHA (`docker compose pull <prev> && up -d`); DB via forward-fix preferred, `pg_restore` from R2 only with approval (destructive). Frontend rollback is Cloudflare-side, independent.

## 7. Observability

- `docker compose ps/logs`, `alembic current`, `curl /health + /ready`, `pg_isready`, `redis-cli ping`, Caddy `caddy status`.
- `LOG_JSON=true`, `LOG_LEVEL=INFO` in prod; Sentry if `SENTRY_DSN` set. Cloudflare analytics for edge errors; GH Actions logs for deploy evidence.

## 8. Cost

- `t3.small` on-demand + 30 GB gp3 + minimal transfer ≈ beta-cheap; add AWS Budget ($20 actual / $40 forecast alerts) + credit tracking. No ALB/NAT/EIP waste.
