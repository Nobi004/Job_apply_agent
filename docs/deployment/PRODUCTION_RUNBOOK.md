# Production Runbook — AWS + Cloudflare

> Host: EC2 `/opt/careeros` (`docker-compose.yml` + `docker-compose.prod.yml`). Edge: Cloudflare. Files: R2. Assumes SSM or SSH access + GH Actions rights.

## Deploy (backend)

```bash
# pre-checks
df -h / ; docker system df
docker compose -f docker-compose.yml -f docker-compose.prod.yml config > /dev/null
./scripts/backup.sh ./backups/pre-$(date +%F-%H%M)
# release
git fetch origin && git rev-parse HEAD  # record SHA
docker compose -f docker-compose.yml -f docker-compose.prod.yml pull
docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm web alembic upgrade head
docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm web alembic current  # == head 59bda3d505e9
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d web scheduler bot
curl -sf https://api.domain.com/health && curl -sf https://api.domain.com/ready
# smoke: register→login→upload→download→ATS→application (staging script abridged)
```

Frontend: Cloudflare Workers deploy via GH (preview → prod promote on `main`). Never part of backend compose.

## Restart

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml restart web
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
curl -sf https://api.domain.com/ready
```

Full-stack restart preserves volumes; verify PG + R2 objects after.

## Rollback

- App: `docker compose ... pull <prev-SHA-tag> && up -d web scheduler bot` (keep last 3 tags). Frontend: Cloudflare rollback to previous deployment (dashboard → Deployments → Rollback).
- DB: forward-fix preferred. `pg_restore` from R2 backup only with approval + stopped writers (`RESTORE_WIPE_CONFIRM=yes ./scripts/restore.sh <dir>`), then `alembic upgrade head`.

## Backup / restore

```bash
./scripts/backup.sh ./backups/$(date +%F)            # db.dump + files.tgz + SHA256SUMS
# upload db.dump to R2 backups bucket (CI/cron does automatically in prod)
RESTORE_WIPE_CONFIRM=yes ./scripts/restore.sh ./backups/<date>  # DESTRUCTIVE
```

Retention: daily 7 / weekly 4. Drill quarterly per `docs/release/DISASTER_RECOVERY.md`.

## Rotate secrets

SSM: `aws ssm put-parameter --name /careeros/prod/<KEY> --value '<new>' --type SecureString --overwrite` → restart service. Host-file: edit `/etc/careeros/.env.prod` (0600) → `up -d`. Never log values. Record rotation in `docs/security/SECRET_ROTATION.md` (dates only).

## Inspect

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
docker compose -f docker-compose.yml -f docker-compose.prod.yml logs --tail=200 web|postgres|redis|scheduler|bot
docker compose exec web alembic current
curl -s https://api.domain.com/health | jq . ; curl -s https://api.domain.com/ready | jq .
df -h ; docker system df ; du -sh /var/lib/docker
docker compose exec postgres pg_isready -U careeros
docker compose exec redis redis-cli ping || docker compose exec -T web python -c "import redis,os;print(redis.from_url(os.environ['REDIS_URL']).ping())"
# R2
aws --endpoint-url $R2_ENDPOINT s3 ls s3://$R2_BUCKET_NAME --recursive | head
# scheduler
docker compose logs --tail=100 scheduler | grep -i "due users\|search complete\|tick"
```

## Check scheduler / disable scheduler

```bash
docker compose up -d --scale scheduler=1  # invariant; never >1
docker compose stop scheduler  # emergency disable (stops automation, API stays up)
docker compose start scheduler # re-enable
```

## Recover failed deployment

1. `docker compose ps` + failing service `logs --tail=300`.
2. If migration failed: `alembic current` vs `heads`; restore pre-deploy backup before retry if data touched.
3. If health fails: `up -d <prev-tag>` rollback, then `/ready` re-check.
4. If edge fails but origin healthy: Cloudflare rollback / DNS proxy toggle + WAF rule review.
5. Record incident + evidence in `docs/release/PRODUCTION_GO_LIVE.md` ledger; NO-GO until P0 cleared.
