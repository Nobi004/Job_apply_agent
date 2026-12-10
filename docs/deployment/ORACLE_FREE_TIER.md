# CareerOS — Oracle Always Free backend + Vercel frontend

**Status:** deployment scaffolding only. No Oracle VM, DNS, Vercel project, data migration, or production cutover has been performed.

## Architecture

| Layer | Target |
|---|---|
| Frontend | Vercel (Next.js 14, project root `frontend/`) |
| API | OCI Ampere A1 Always Free VM, FastAPI `src.api.free_demo:app` |
| Database | SQLite on persistent VM filesystem |
| Resume files | Persistent VM filesystem |
| TLS | Caddy reverse proxy |
| Backup | SQLite online snapshot + file archive; off-VM copy required |

This keeps the existing isolated free edition, rather than activating the broader paid/full-platform entrypoint. No PostgreSQL, Redis, paid AI provider, paid scraper, billing, or worker is required for this deployment.

## Free-tier constraints

Oracle's Always Free Ampere A1 allowance is up to 2 OCPUs and 12 GB RAM total, plus up to 200 GB combined block volume and 20 GB Object Storage for a free-only account. Always Free compute is limited to the tenancy home region and capacity is not guaranteed. Oracle may reclaim qualifying idle compute instances after a seven-day observation period. Account verification commonly requires a valid payment card and may include a temporary authorization hold. Always Free is not an uptime SLA and zero usage charges are not guaranteed if you exceed the limits or provision non-free resources.

Official references: [Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), [FAQ](https://www.oracle.com/cloud/free/faq/), [Sign-up](https://docs.oracle.com/en-us/iaas/Content/GSG/Tasks/signingup_topic-Sign_Up_for_Free_Oracle_Cloud_Promotion.htm).

## Provisioning

1. Create one Oracle account; do not create duplicate accounts. Select a home region with reasonable latency to Bangladesh. The home region cannot be changed later.
2. Provision Ubuntu LTS on `VM.Standard.A1.Flex`, only if the console marks it Always Free eligible. Do not exceed 2 OCPUs / 12 GB RAM combined.
3. Allocate block storage within the Always Free quota. Attach a public IPv4. Allow TCP 22 only from your admin IP, and TCP 80/443 publicly. Never expose 8000/5432/6379.
4. If A1 returns out-of-host-capacity, wait/retry or try another eligible availability domain. Do not select a paid shape.
5. Point a domain hostname (e.g. `api.example.com`) at the VM public IP. Caddy needs public DNS and inbound 80/443 for certificate issuance.

## VM setup

Install Docker Engine and Compose plugin using the official Docker Ubuntu instructions. Then:

```bash
sudo mkdir -p /opt/careeros/data /opt/careeros/backups /opt/careeros/caddy/data /opt/careeros/caddy/config
sudo chown -R 10001:10001 /opt/careeros/data
sudo chmod 700 /opt/careeros
git clone https://github.com/Nobi004/Job_apply_agent.git
cd Job_apply_agent
git checkout feat/oracle-free-tier-migration
cp .env.oracle.example .env.oracle
chmod 600 .env.oracle
```

Edit `.env.oracle`: set API hostname, ACME email, two different random secrets (e.g. run `openssl rand -hex 32` twice), Google OAuth credentials, and the actual Vercel frontend origin. Keep `BILLING_ENABLED=false`. Do not add paid provider credentials.

Validate and start:

```bash
docker compose --env-file .env.oracle -f docker-compose.oracle.yml config
docker compose --env-file .env.oracle -f docker-compose.oracle.yml up -d --build
docker compose --env-file .env.oracle -f docker-compose.oracle.yml ps
docker compose --env-file .env.oracle -f docker-compose.oracle.yml logs -f api
```

Persistent data is mounted from `/opt/careeros/data` to `/home/careeros-demo`. The SQLite file is `/opt/careeros/data/demo.db`; uploaded resumes are in `/opt/careeros/data/data/resumes`. Do not remove this directory when updating containers.

## Vercel setup

Create a Vercel project from this repository:
- Framework: Next.js
- Root Directory: `frontend`
- Install: `npm ci`
- Build: `npm run build`
- Leave output directory at Next.js default (not static export).

Set Production and Preview environment variables:
- `NEXT_PUBLIC_FREE_DEMO=true`
- `NEXT_PUBLIC_API_URL=/api`
- `BACKEND_URL=https://api.example.com`

The existing `frontend/next.config.js` rewrites `/api/:path*` to `BACKEND_URL` at build time. Keep the API origin HTTPS. After Vercel creates the production URL, update `FRONTEND_URL` and `GOOGLE_REDIRECT_URI=https://<vercel-host>/api/auth/google/callback` on the VM, register the exact redirect URI in Google Cloud Console, and restart the API container. For a custom frontend domain, update all three locations together.

## Backups and recovery

Run `scripts/oracle_backup.sh` daily. It uses SQLite's online backup API and archives the database snapshot and resume files, retaining checksum metadata. A same-VM archive is not disaster recovery: copy archives off the VM to OCI Object Storage (within its free quota) or a trusted computer. OCI Always Free Object Storage has a limited allowance; check the current console quotas before use. No bucket is provisioned by this repository.

Restore test: stop the API; preserve the current data directory; extract the archive into `/opt/careeros/data`; move `.demo.db.backup` to `demo.db`; ensure the `data/` subdirectory is present and ownership is UID/GID 10001; start the API and verify account/resume counts. Do not delete the source backup until login and resume reads are proven.

Example daily cron (adjust repo path):

```cron
15 2 * * * cd /opt/careeros/Job_apply_agent && ./scripts/oracle_backup.sh >> /var/log/careeros-backup.log 2>&1
```

## Azure data migration and cutover

If the Azure app/database are still accessible, export the SQLite database and the entire `/home/careeros-demo/data` tree as a consistent pair before retiring it. Copy both to the Oracle persistent directory before first real-user use. This branch does not automate Azure export/import. Validate user counts, resume metadata, file checksums, and ownership after restore. If Azure is already inaccessible, do not claim the old data has been recovered.

## Acceptance checklist

- [ ] Oracle account created and left on Free Tier (not Pay As You Go).
- [ ] A1 VM and block volume are explicitly within Always Free limits.
- [ ] Firewall/NSG allows only SSH from admin IP plus HTTP/HTTPS.
- [ ] API hostname resolves and `https://api.example.com/health` returns 200.
- [ ] Vercel frontend deployed with the three environment variables.
- [ ] Google OAuth login/return tested on the real Vercel URL.
- [ ] Profile, saved jobs, applications, and resume upload/list/read/delete persist after container recreation.
- [ ] Backup checksum verified and archive copied off-VM.
- [ ] Azure data imported and verified if still available.
- [ ] Only after acceptance: change public links / retire Azure.

## Explicitly not done

This branch does not create the Oracle account/VM, configure a DNS provider, create a Vercel project, store secrets, migrate Azure data, provision OCI Object Storage, or change production traffic. Review and test before merging to a deployment branch.
