# Manual Deployment Guide — Backend on Pipra Host VPS, Frontend on Vercel

> **Style:** step-by-step, run everything yourself, in order.
> **Stop points:** every phase ends with a 🛑 **Checkpoint**. If a checkpoint does not match
> what this guide says, STOP and ask for help before continuing.
>
> **Target:**
>
> ```
> User ──► https://app.<DOMAIN>      (Vercel — Next.js frontend)
>               │  rewrite /api/* ──► server-side proxy
>               ▼
>          https://api.<DOMAIN>  ──► Caddy :443 on VPS (auto TLS)
>                                       │ loopback 127.0.0.1:8000
>                                       ▼
>                          Docker compose on famatex (2.28.69.247)
>                          web · postgres · redis · bot · scheduler
>                          (frontend service DISABLED in this stack)
> ```
>
> **Servers / accounts involved**
>
> | Thing | Value |
> |---|---|
> | VPS | `famatex` — `2.28.69.247` (IPv6 `2a01:4f8:1c16:975a::/64`), Ubuntu 24.04, cx23: 2 vCPU / 4 GB / 40 GB |
> | Repo | `https://github.com/Nobi004/Job_apply_agent` |
> | Frontend | Vercel (root directory `frontend/`) |
> | Your machine | Windows + PowerShell (OpenSSH client built in) |
>
> **Placeholders used below — replace everywhere:**
> `<DOMAIN>` = your domain (e.g. `example.com`) · `api.<DOMAIN>` = backend host ·
> `app.<DOMAIN>` = frontend host · `<VERCEL_URL>` = your `*.vercel.app` URL ·
> `<TAG>` = short git SHA (e.g. `a1b2c3d`)

---

## Phase 0 — Decide 4 things (10 minutes)

You cannot start Phase 1 without #1 and #3.

| # | Decision | Options | Recommendation |
|---|---|---|---|
| **1** | **Domain** — the backend MUST have an HTTPS hostname. Vercel is `https://`, so the browser will block `http://2.28.69.247` (mixed content). | (a) Buy one: Pipra Host panel → Domains, or Cloudflare/Namecheap/GoDaddy. ~Tk 300–800 first year. (b) Free subdomain: is-a.dev / duckdns.org | **(a)** Buy a cheap `.xyz`/`.com` |
| **2** | **Frontend CD** | (a) Vercel Git integration (push = auto deploy, PR = preview) (b) Vercel CLI inside GitHub Actions | **(a)** — zero token handling, preview deploys free |
| **3** | **File storage** — `src/config.py` lines 170–183 **crash the app in production unless `STORAGE_BACKEND=r2`** | (a) Configure Cloudflare R2 (free tier, steps in `docs/deployment/R2.md`) (b) Relax the validator to allow `local` on a single VPS (code change, ~5 lines) | **(b)** for a first single-VPS deploy — simpler, acceptable with nightly off-site backups. Choose (a) if you already have R2 |
| **4** | **Playwright/Chromium in the prod image?** — current `Dockerfile` has no browser; the ATS form filler silently falls back to dict-based filling | (a) Ship without browser automation first (b) Add Chromium to the image | **(a)** first — add (b) later as a sizeable follow-up |

Also have ready:
- [ ] GitHub account with admin access to `Nobi004/Job_apply_agent`
- [ ] Vercel account (free Hobby plan is enough)
- [ ] Cloudflare account for DNS (free) — recommended even if you buy the domain elsewhere
- [ ] A working Google OAuth app (you'll update its redirect URI in Phase 4)
- [ ] Telegram bot token (if you use the bot service)

### 0.1 Check your current git state (Windows PowerShell)

```powershell
cd "D:\End to End projects\job apply\Job_apply_agent"
git status
git branch --show-current        # currently: codex/azure-free-demo
git remote show origin | Select-String "HEAD branch"   # find your default branch
```

- [ ] Note the **default branch** (`main` or `develop`). All CD triggers below assume it — substitute yours.
- [ ] Commit or stash anything in progress on your current branch.

```powershell
git fetch origin
git switch -c deploy/pipra-vercel origin/<DEFAULT_BRANCH>
```

🛑 **Checkpoint 0:** You know your `<DOMAIN>`, decisions 1–4 are made, and you are on a fresh branch `deploy/pipra-vercel`.

---

## Phase 1 — One-time VPS provisioning

> Order matters: **test inbound ports first** — you had ticket `#SBR8033B0`
> "VPS inbound ports unreachable" in Sep 2026. If 80/443 are blocked at the
> provider level, nothing else in this phase can work.

### 1.1 Test inbound ports from your machine (PowerShell)

```powershell
Test-NetConnection 2.28.69.247 -Port 80
Test-NetConnection 2.28.69.247 -Port 443
Test-NetConnection 2.28.69.247 -Port 22
```

- [ ] All three: `TcpTestSucceeded : True`
- ❌ If 80/443 fail → log in to `control.piprahost.com` → your service → **Open Control Panel** → firewall/security rules → allow TCP 80 + 443. Re-test. Still failing → open a Pipra support ticket (reference `#SBR8033B0`).

### 1.2 First SSH login + create a deploy user

```powershell
ssh root@2.28.69.247
```

On the server:

```bash
adduser deploy
usermod -aG sudo deploy
# give deploy user SSH key access (run from YOUR machine in a new PowerShell window):
```

```powershell
# on your machine — generate a dedicated deploy key if you don't have one
ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\pipra_deploy" -N '""'
type "$env:USERPROFILE\.ssh\pipra_deploy.pub"   # copy the output
```

Back on the server (as root):

```bash
mkdir -p /home/deploy/.ssh && chmod 700 /home/deploy/.ssh
echo "PASTE_YOUR_PUBLIC_KEY_HERE" >> /home/deploy/.ssh/authorized_keys
chmod 600 /home/deploy/.ssh/authorized_keys
chown -R deploy:deploy /home/deploy/.ssh
```

Test it from your machine (new window): `ssh -i $env:USERPROFILE\.ssh\pipra_deploy deploy@2.28.69.247`

### 1.3 Firewall (UFW) — as root on server

```bash
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
ufw status
```

- [ ] Output lists `22, 80, 443/tcp` ALLOW from Anywhere.

### 1.4 Install Docker + Compose plugin

As root (or sudo) on the server:

```bash
apt-get update
apt-get install -y ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
usermod -aG docker deploy
```

Verify:

```bash
docker --version && docker compose version
docker run --rm hello-world
```

- [ ] Both commands print versions; `hello-world` prints its message.

### 1.5 Add 4 GB swap (required — 4 GB RAM + Chromium builds will OOM without it)

```bash
fallocate -l 4G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
printf 'vm.swappiness=10\nvm.vfs_cache_pressure=50\n' > /etc/sysctl.d/99-swap.conf
sysctl -p /etc/sysctl.d/99-swap.conf
free -h
```

- [ ] `free -h` shows a `Swap:` line of `4.0Gi`.

### 1.6 Install Caddy (auto Let's Encrypt TLS)

```bash
apt-get install -y debian-keyring debian-archive-keyring apt-transport-https curl
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
apt-get update
apt-get install -y caddy
```

Write the Caddyfile:

```bash
cat > /etc/caddy/Caddyfile <<'EOF'
api.<DOMAIN> {
    reverse_proxy 127.0.0.1:8000
}
EOF
# replace <DOMAIN> first! e.g. api.example.com
systemctl enable caddy
systemctl restart caddy
journalctl -u caddy --no-pager -n 20
```

> If you later want a simple "it works" page too, you can test TLS now with a
> temporary block pointing at any local port, but the 502 check in 1.9 is enough.

### 1.7 DNS records

At your DNS provider (Cloudflare recommended, **DNS-only / grey cloud** for `api` — an orange-cloud proxy breaks Caddy's HTTP-01 challenge):

| Type | Name | Value | Proxy |
|---|---|---|---|
| A | `api` | `2.28.69.247` | **DNS only** (grey) |
| CNAME | `app` | `cname.vercel-dns.com` | DNS only (add in Phase 4 — Vercel will confirm) |

- [ ] `nslookup api.<DOMAIN>` returns `2.28.69.247` from your machine.

### 1.8 Server layout + secrets file

```bash
# as deploy user
mkdir -p /opt/careeros && cd /opt/careeros
```

Create the production env file (this file NEVER goes into git):

```bash
nano /opt/careeros/.env      # or use your editor
```

Paste and fill (values explained in Phase 2.3):

```bash
# ── Core ───────────────────────────────────────
POSTGRES_PASSWORD=<long-random-string>
JWT_SECRET_KEY=<long-random-string>
ENVIRONMENT=production

# ── URLs ──────────────────────────────────────
FRONTEND_URL=https://app.<DOMAIN>
CORS_ORIGINS=https://app.<DOMAIN>,https://<VERCEL_URL>

# ── LLM (NEVER ollama on this box — needs 5-6 GB RAM) ──
LLM_PROVIDER=openrouter
LLM_MODEL=
LLM_API_KEY=
OPENROUTER_API_KEY=<your-key>

# ── Storage (Decision 3) ──────────────────────
STORAGE_BACKEND=local
# ...if you chose R2 instead, fill all R2_* vars per docs/deployment/R2.md

# ── Optional integrations ─────────────────────
TELEGRAM_ENABLED=false
TELEGRAM_BOT_TOKEN=
TELEGRAM_BOT_USERNAME=
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=https://api.<DOMAIN>/auth/google/callback
SENTRY_DSN=
BILLING_ENABLED=false
```

Generate secrets with:

```powershell
# PowerShell
-join ((1..48) | ForEach-Object { [char](Get-Random -Minimum 33 -Maximum 126) })
```

```bash
chmod 600 /opt/careeros/.env
```

### 1.9 🛑 Checkpoint 1

Run from your machine:

```powershell
curl.exe -i https://api.<DOMAIN>/health
```

Expected: an HTTP response — **`502` is SUCCESS at this stage** (Caddy is up, TLS works, backend not deployed yet). Connection errors / certificate errors = something in 1.6 or 1.7 is wrong.

Also: `ssh deploy@2.28.69.247 "free -h && df -h / && docker --version"` shows 4 GB swap, ~40 GB disk, Docker installed.

---

## Phase 2 — Repository changes for the Pipra target

All commands local, in `D:\End to End projects\job apply\Job_apply_agent` on branch `deploy/pipra-vercel`.

### 2.1 New overlay: `docker-compose.pipra.yml`

Create this file at the repo root (mirrors `docker-compose.prod.yml`, but for Vercel-hosted frontend):

```yaml
# Pipra Host (famatex) overlay.
# Usage: docker compose -f docker-compose.yml -f docker-compose.pipra.yml up -d
#
#  - Disables the `frontend` service (Vercel hosts it) via a profile that is
#    never enabled, so plain `up` skips building/starting it.
#  - Binds `web` to loopback only (host Caddy fronts :443 → 127.0.0.1:8000).
#  - Requires production-safe env from /opt/careeros/.env (fail fast on missing).

services:
  frontend:
    profiles:
      - frontend-local     # start it manually only for local full-stack testing

  web:
    ports:
      - "127.0.0.1:8000:8000"
    environment:
      - ENVIRONMENT=production
      - CORS_ORIGINS=${CORS_ORIGINS:?CORS_ORIGINS must be set (e.g. https://app.domain.com)}
      - FRONTEND_URL=${FRONTEND_URL:?FRONTEND_URL must be set (e.g. https://app.domain.com)}
      - LLM_PROVIDER=${LLM_PROVIDER:?LLM_PROVIDER must be set (openrouter)}
      - LOG_JSON=true
      - LOG_LEVEL=${LOG_LEVEL:-INFO}
      - STORAGE_BACKEND=${STORAGE_BACKEND:-local}
      - R2_ACCOUNT_ID=${R2_ACCOUNT_ID:-}
      - R2_ACCESS_KEY_ID=${R2_ACCESS_KEY_ID:-}
      - R2_SECRET_ACCESS_KEY=${R2_SECRET_ACCESS_KEY:-}
      - R2_BUCKET_NAME=${R2_BUCKET_NAME:-}
      - R2_ENDPOINT=${R2_ENDPOINT:-}
    image: ${WEB_IMAGE:-careeros-web:prod}

  bot:
    environment:
      - ENVIRONMENT=production
      - LLM_PROVIDER=${LLM_PROVIDER:?LLM_PROVIDER must be set (openrouter)}
    image: ${WEB_IMAGE:-careeros-web:prod}
    deploy:
      replicas: 1
    labels:
      - "careeros.singleton=true"

  scheduler:
    environment:
      - ENVIRONMENT=production
      - LLM_PROVIDER=${LLM_PROVIDER:?LLM_PROVIDER must be set (openrouter)}
    image: ${WEB_IMAGE:-careeros-web:prod}
    deploy:
      replicas: 1
    labels:
      - "careeros.singleton=true"
```

### 2.2 Update the guard tests so CI accepts the new overlay

- `tests/test_prod_compose.py` — add a case asserting: `frontend` has a profile (so it's skipped in prod), `web` binds `127.0.0.1:8000`, `LLM_PROVIDER`/`CORS_ORIGINS`/`FRONTEND_URL` are required (`:?`).
- `scripts/assert_single_scheduler.sh` — if it hardcodes the prod overlay filename, add the pipra overlay.

Run locally:

```powershell
cd "D:\End to End projects\job apply\Job_apply_agent"
python -m pytest tests/test_prod_compose.py -q
```

- [ ] Tests pass.

### 2.3 Decision 3 implementation

**Option B (recommended): allow `local` storage in production**

In `src/config.py`, the validator at lines ~168–183 raises
`STORAGE_BACKEND must be 'r2' in production`. Change the production branch so
`local` is permitted **when an explicit escape hatch is set**, e.g.:

```python
if self.environment == "production" and self.storage_backend != "r2":
    if os.getenv("ALLOW_LOCAL_STORAGE") != "true":
        raise ValueError("STORAGE_BACKEND must be 'r2' in production (or set ALLOW_LOCAL_STORAGE=true)")
```

Then in `/opt/careeros/.env` add:

```bash
ALLOW_LOCAL_STORAGE=true
STORAGE_BACKEND=local
```

**Option A (R2):** follow `docs/deployment/R2.md`, fill all `R2_*` vars in `/opt/careeros/.env`, leave `STORAGE_BACKEND=r2`.

> If you skip this step the container will **crash-loop on boot** with
> `STORAGE_BACKEND must be 'r2' in production` in `docker logs`.

### 2.4 Optional: stop the migration race

`entrypoint.sh` runs `alembic upgrade head` on **every** container start (web, bot, scheduler). `scheduler` only waits for postgres/redis, so it can race `web`. Pick one:

- **(a) Do nothing for now** (web starts first in practice; alembic is fast) — acceptable for v1.
- **(b) Preferred:** in `entrypoint.sh`, only migrate when told to:

```sh
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "Running database migrations..."
  alembic upgrade head
fi
```

and set `RUN_MIGRATIONS=false` for `bot` + `scheduler` in `docker-compose.pipra.yml`.

### 2.5 Commit

```powershell
git add docker-compose.pipra.yml src/config.py tests/ docs/deployment/PIPRA_VERCEL_MANUAL_GUIDE.md
git commit -m "deploy: pipra overlay, local-storage escape hatch, manual guide"
git push -u origin deploy/pipra-vercel
```

🛑 **Checkpoint 2:** push succeeded; `pytest tests/test_prod_compose.py -q` is green.

---

## Phase 3 — Manual backend deploy (prove it works before automating)

### 3.1 Get the code onto the server

Simplest v1: copy the repo (excluding heavy dirs) with `scp`/`rsync` from PowerShell:

```powershell
# from the repo root — adjust excludes to taste
tar -czf "$env:TEMP\careeros-src.tar.gz" --exclude=node_modules --exclude=.git --exclude=.venv --exclude=__pycache__ --exclude=frontend .
scp "$env:TEMP\careeros-src.tar.gz" deploy@2.28.69.247:/opt/careeros/
```

On the server:

```bash
cd /opt/careeros
tar -xzf careeros-src.tar.gz
rm careeros-src.tar.gz
ls docker-compose.yml docker-compose.pipra.yml .env
```

- [ ] All three files present, and `.env` still has your secrets (extraction must not overwrite it — if `tar` did overwrite `.env`, restore from your local copy).

### 3.2 Build and start

```bash
cd /opt/careeros
docker compose -f docker-compose.yml -f docker-compose.pipra.yml up -d --build
```

- [ ] First build takes several minutes (Python deps + LibreOffice).
- [ ] `docker compose -f docker-compose.yml -f docker-compose.pipra.yml ps` — `web`, `postgres`, `redis` = `healthy` (bot/scheduler `running`).

### 3.3 Verify

```bash
docker compose -f docker-compose.yml -f docker-compose.pipra.yml ps
docker compose -f docker-compose.yml -f docker-compose.pipra.yml logs --tail 50 web
docker exec $(docker compose -f docker-compose.yml -f docker-compose.pipra.yml ps -q postgres) \
  psql -U careeros -d careeros -c "\dt" | head -20
free -h && df -h /
```

From your machine:

```powershell
curl.exe -i https://api.<DOMAIN>/health
```

- [ ] **`HTTP/1.1 200`** with a healthy payload.
- [ ] Migration tables exist (psql `\dt` non-empty).
- [ ] `free -h` still shows **≥ 1.5 GB available** beside your existing app.

### 3.4 CORS sanity check

```powershell
curl.exe -i -X OPTIONS "https://api.<DOMAIN>/api/health" -H "Origin: https://app.<DOMAIN>" -H "Access-Control-Request-Method: GET"
```

- [ ] Response includes `access-control-allow-origin: https://app.<DOMAIN>`.

### 3.5 Smoke-test the API directly

Open `https://api.<DOMAIN>/docs` (FastAPI Swagger) in your browser — it loads.

### 3.6 🛑 Checkpoint 3

`/health` = 200 over real TLS, DB migrated, ≥1.5 GB RAM free, CORS headers present.
**If any line fails: `docker compose ... logs <service>` and stop here to ask for help.**

---

## Phase 4 — Frontend on Vercel

### 4.1 Import the repo

1. Go to **vercel.com → Add New → Project** → import `Nobi004/Job_apply_agent`.
2. **Root Directory:** `frontend` (click *Browse* and select it).
3. Framework preset should auto-detect **Next.js**. Build command `next build`, output default.
4. Do **not** deploy yet — set env vars first (step 4.2).

### 4.2 Environment variables (Project → Settings → Environment Variables)

| Key | Value | Environments |
|---|---|---|
| `BACKEND_URL` | `https://api.<DOMAIN>` | Production, Preview |
| `NEXT_PUBLIC_API_URL` | `/api` | Production, Preview |
| `NEXT_PUBLIC_BILLING_ENABLED` | `false` | Production, Preview |

> `BACKEND_URL` is **server-side only** — it powers the `/api/:path*` rewrite in
> `frontend/next.config.js`, so the browser only ever talks to `app.<DOMAIN>/api/*`
> (same-origin → no CORS, no cookie problems).

### 4.3 First deploy

Push your branch (or merge to the default branch and use Production):

```powershell
git push origin deploy/pipra-vercel
```

- [ ] Vercel build succeeds.
- 🛑 If the build fails on `output: "standalone"` — stop and ask; the fix is gating that line with `process.env.VERCEL`.

### 4.4 Custom domain

1. Vercel → Project → **Domains** → add `app.<DOMAIN>`.
2. Vercel shows a CNAME → add it at your DNS provider (Phase 1.7 table).
3. Wait for "Valid Configuration" → TLS auto-issues.

- [ ] `https://app.<DOMAIN>` loads the login page.

### 4.5 Point external callbacks at the new URLs

| Where | Change to |
|---|---|
| Google Cloud Console → OAuth client → **Authorized redirect URIs** | `https://api.<DOMAIN>/auth/google/callback` |
| Server `/opt/careeros/.env` → `GOOGLE_REDIRECT_URI` | same value |
| Server `.env` → `FRONTEND_URL`, `CORS_ORIGINS` | `https://app.<DOMAIN>` (+ your `*.vercel.app` for preview) |
| Telegram webhook (if used) | `https://api.<DOMAIN>/...` (per your bot code) |
| After changing `.env`: | `docker compose -f docker-compose.yml -f docker-compose.pipra.yml up -d` (to restart with new env) |

### 4.6 End-to-end test on the real URLs

Open `https://app.<DOMAIN>` and run through:

- [ ] Register → logout → login (session survives refresh ← this proves the rewrite + cookies)
- [ ] Google login
- [ ] A job search / dashboard load (data flows through `/api/*` → Vercel → VPS)
- [ ] Telegram bot reply (if enabled)
- [ ] DevTools → Network: API calls show `https://app.<DOMAIN>/api/...` with **200**, no CORS errors in Console

### 4.7 🛑 Checkpoint 4

Full user journey works at `https://app.<DOMAIN>` with zero console errors.

---

## Phase 5 — CI (GitHub Actions)

Create `.github/workflows/ci.yml`:

```yaml
name: CI

on:
  push:
    branches: [main, develop]        # ← your default branch
  pull_request:

jobs:
  backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: pip
      - name: Install deps
        run: pip install -r requirements.txt -r requirements-dev.txt
      - name: Lint
        run: ruff check . || flake8 .
      - name: Type check
        run: mypy src || true            # tighten to blocking once clean
      - name: Tests
        run: pytest -q --ignore=tests/test_sprint_6e.py
      - name: Prod compose guards
        run: |
          bash scripts/assert_single_scheduler.sh
          pytest tests/test_prod_compose.py -q

  frontend:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: frontend
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 20
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - run: npm ci
      - run: npm run lint
      - run: npm run typecheck
      - run: npm run build
```

> Adjust `ruff`/`mypy`/`requirements-dev.txt` names to whatever your repo
> actually uses (check `pyproject.toml` / `requirements-dev.txt`).

- [ ] Open a PR → both jobs green. 🛑 If tests fail here that passed locally, stop and ask.

---

## Phase 6 — CD: backend to Pipra (GHCR + SSH)

**Pattern:** Actions builds the image → pushes to GitHub Container Registry → SSHes to the VPS → pulls → migrates → restarts → health gate → auto-rollback on failure.
The 2-vCPU VPS never builds anything (only pulls).

### 6.1 One-time: deploy script on the server

Create `/opt/careeros/deploy.sh` (as `deploy` user) — this is what CI calls:

```bash
#!/usr/bin/env bash
set -euo pipefail
cd /opt/careeros

NEW_TAG="${1:?usage: deploy.sh <tag>}"
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.pipra.yml"
HEALTH_URL="https://api.<DOMAIN>/health"
PREV_FILE=".prev_image"
export WEB_IMAGE="ghcr.io/nobi004/job_apply_agent:${NEW_TAG}"

PREV="$(cat "$PREV_FILE" 2>/dev/null || echo "")"

echo "==> pulling ${WEB_IMAGE}"
docker pull "${WEB_IMAGE}"

echo "==> migrations"
docker compose run --rm --no-deps web alembic upgrade head

echo "==> starting stack"
docker compose up -d --no-build

echo "==> health gate (60s)"
ok=0
for i in $(seq 1 12); do
  if curl -fsS "$HEALTH_URL" >/dev/null 2>&1; then ok=1; break; fi
  sleep 5
done

if [ "$ok" != "1" ]; then
  echo "!! health check FAILED"
  if [ -n "$PREV" ]; then
    echo "==> rolling back to ${PREV}"
    export WEB_IMAGE="$PREV"
    docker compose up -d --no-build || true
  fi
  exit 1
fi

echo "${WEB_IMAGE}" > "$PREV_FILE"
echo "==> deployed OK: ${WEB_IMAGE}"
```

```bash
chmod +x /opt/careeros/deploy.sh
```

> Image name must be **lowercase** — GitHub Packages rejects `Nobi004/...`, so use
> `ghcr.io/nobi004/job_apply_agent`.

### 6.2 One-time: GitHub secrets

Repo → **Settings → Secrets and variables → Actions**, add to an **Environment** named `production` (create it; optionally add a required reviewer for manual approval):

| Secret | Value |
|---|---|
| `SSH_HOST` | `2.28.69.247` |
| `SSH_USER` | `deploy` |
| `SSH_PRIVATE_KEY` | full contents of `~/.ssh/pipra_deploy` (including BEGIN/END lines) |

`GITHUB_TOKEN` (for GHCR) is automatic.

### 6.3 Workflow: `.github/workflows/deploy-backend.yml`

```yaml
name: Deploy Backend (Pipra)

on:
  push:
    branches: [main]                  # ← your default branch
    paths:
      - "src/**"
      - "alembic/**"
      - "Dockerfile"
      - "requirements.txt"
      - "docker-compose*.yml"
      - "entrypoint.sh"
      - ".github/workflows/deploy-backend.yml"

concurrency:
  group: deploy-backend
  cancel-in-progress: false

env:
  IMAGE: ghcr.io/nobi004/job_apply_agent

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    outputs:
      tag: ${{ steps.meta.outputs.tag }}
    steps:
      - uses: actions/checkout@v4
      - id: meta
        run: echo "tag=sha-$(git rev-parse --short HEAD)" >> "$GITHUB_OUTPUT"
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/build-push-action@v6
        with:
          context: .
          file: Dockerfile
          push: true
          tags: |
            ${{ env.IMAGE }}:${{ steps.meta.outputs.tag }}
            ${{ env.IMAGE }}:latest
          cache-from: type=gha
          cache-to: type=gha,mode=max

  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/checkout@v4
      - name: Setup SSH
        run: |
          mkdir -p ~/.ssh
          printf '%s\n' "${{ secrets.SSH_PRIVATE_KEY }}" > ~/.ssh/id_ed25519
          chmod 600 ~/.ssh/id_ed25519
          ssh-keyscan -H "${{ secrets.SSH_HOST }}" >> ~/.ssh/known_hosts
      - name: Ship compose files + deploy script
        run: |
          scp -i ~/.ssh/id_ed25519 docker-compose.yml docker-compose.pipra.yml \
            deploy.sh "${{ secrets.SSH_USER }}@${{ secrets.SSH_HOST }}:/opt/careeros/"
      - name: Deploy
        run: |
          ssh -i ~/.ssh/id_ed25519 "${{ secrets.SSH_USER }}@${{ secrets.SSH_HOST }}" \
            "bash /opt/careeros/deploy.sh ${{ needs.build.outputs.tag }}"
```

> Notes: `.env` is **never** shipped by CI — it lives only on the server.
> The health gate inside `deploy.sh` is what turns a bad deploy into a rollback.

### 6.4 Test the pipeline

```powershell
git add .github/workflows/ deploy.sh
git commit -m "ci: backend CD via GHCR + SSH with health gate and rollback"
git push
```

- [ ] Merge to default branch → `build` job pushes image → `deploy` job runs → workflow green.
- [ ] On server: `cat /opt/careeros/.prev_image` shows the new tag; `https://api.<DOMAIN>/health` = 200.
- [ ] (Worth doing once) Force a failure — e.g. temporarily break `/health` — and confirm the job goes red **and** the stack rolls back. Revert.

🛑 **Checkpoint 6:** a normal push to the default branch deploys the backend unattended, and a failing health check auto-rolls-back.

---

## Phase 7 — CD: frontend to Vercel

### 7.1 Option A (recommended) — Git integration

1. Vercel → Project → **Settings → Git** → connect `Nobi004/Job_apply_agent`.
2. Set **Production Branch** = your default branch, **Root Directory** = `frontend`.
3. Done: every push → Preview deployment; every merge to default → Production.

- [ ] Push a branch → preview URL appears; merge → production updates.

### 7.2 Option B — Vercel CLI in Actions (only if you want gated/order deploys)

Create Vercel tokens (vercel.com → Account Settings → Tokens) and add repo secrets
`VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID`, then a workflow step:

```yaml
- name: Deploy to Vercel
  run: |
    npm i -g vercel@latest
    vercel pull --yes --environment=production --token=${{ secrets.VERCEL_TOKEN }}
    vercel build --prod --token=${{ secrets.VERCEL_TOKEN }}
    vercel deploy --prebuilt --prod --token=${{ secrets.VERCEL_TOKEN }}
```

Optionally gate it: `needs: [deploy-backend]` on the same workflow so the API is live first.

---

## Phase 8 — Hardening & operations

- [ ] **Backups (do this before you have data you care about)**
  - Pipra panel → your service → enable **Backups** (currently *not enabled*).
  - Nightly off-site: adapt `scripts/backup.sh` + `scripts/backup_cron.sh` to `pg_dump` → R2/S3:
    ```bash
    crontab -e
    # 03:30 daily
    30 3 * * * cd /opt/careeros && ./scripts/backup.sh >> /var/log/careeros-backup.log 2>&1
    ```
  - **Test `scripts/restore.sh` once for real.** Untested backups don't exist.
- [ ] **Disk hygiene (40 GB fills with build cache)**
  ```bash
  ( crontab -l 2>/dev/null; echo "0 4 * * * docker builder prune -f --keep-storage 3GB" ) | crontab -
  df -h / # alert yourself at 80%
  ```
- [ ] **External health monitoring** — free UptimeRobot/UptimeKFuma watch `https://api.<DOMAIN>/health` (5 min interval).
- [ ] **Sentry** — set `SENTRY_DSN` in `/opt/careeros/.env` if you have a project.
- [ ] **Log rotation** — already handled in base compose (10 MB × 3) ✓
- [ ] **Docs** — mark `AWS.md` / `AZURE_CICD.md` as "superseded for the Pipra target" at their top; this file is the runbook.
- [ ] **Memory watch** — after a week of real traffic: `ssh deploy@2.28.69.247 "free -h && docker stats --no-stream"`. If available RAM regularly drops below ~500 MB, decide about bot/scheduler or plan a plan upgrade.

---

## Phase 9 — Cutover & final verification checklist

| # | Check | Where | Expected |
|---|---|---|---|
| 1 | Frontend loads | `https://app.<DOMAIN>` | login page, no console errors |
| 2 | API healthy | `https://api.<DOMAIN>/health` | 200 |
| 3 | API docs | `https://api.<DOMAIN>/docs` | Swagger UI |
| 4 | Register/login/session refresh | browser | stays logged in |
| 5 | Google OAuth round trip | browser | returns to `app.<DOMAIN>` logged in |
| 6 | API traffic path | DevTools Network | calls go to `app.<DOMAIN>/api/*`, 200s |
| 7 | Job search + apply flow | app | results render; Playwright absent → dict fallback (per Decision 4) |
| 8 | Telegram bot (if enabled) | phone | responds |
| 9 | CI green | GitHub Actions PR | both jobs pass |
| 10 | CD green | push to default | image built + deployed + health 200 |
| 11 | Rollback path | `deploy.sh` | tested once in 6.4 |
| 12 | Server headroom | `free -h` on VPS | ≥1.5 GB available, swap present |
| 13 | Backups | panel + cron log | enabled, one successful dump |
| 14 | Disk | `df -h /` | < 80% |
| 15 | Existing app unaffected | your other app | still serving normally |

---

## Secrets & config matrix (where each secret lives)

| Secret | Server `.env` | GitHub Secrets | Vercel Env | External console |
|---|---|---|---|---|
| `POSTGRES_PASSWORD`, `JWT_SECRET_KEY` | ✅ | ❌ | ❌ | — |
| `OPENROUTER_API_KEY`, `LLM_*` | ✅ | ❌ | ❌ | OpenRouter |
| `SSH_PRIVATE_KEY` / `SSH_HOST` / `SSH_USER` | (key on server) | ✅ (Environment `production`) | ❌ | — |
| `BACKEND_URL`, `NEXT_PUBLIC_API_URL` | ❌ | ❌ | ✅ | — |
| `GOOGLE_CLIENT_ID/SECRET` | ✅ | ❌ | ❌ | Google Cloud Console (redirect URI → `api.<DOMAIN>`) |
| `TELEGRAM_BOT_TOKEN` | ✅ | ❌ | ❌ | BotFather |
| `R2_*` (if Option A) | ✅ | ❌ | ❌ | Cloudflare |
| `GITHUB_TOKEN` | ❌ | automatic | ❌ | — |
| `VERCEL_TOKEN` (only Option B) | ❌ | ✅ | ❌ | Vercel |

**Rules:** `.env` is never committed (`.gitignore` already covers it) · never pass secrets via workflow `run:` echo · rotate `JWT_SECRET_KEY` if it ever leaks (logs everyone out).

---

## Troubleshooting quick reference

| Symptom | Likely cause | Fix |
|---|---|---|
| `curl https://api.<DOMAIN>/health` → connection refused/timeout | Inbound 80/443 blocked | Phase 1.1 — Pipra panel firewall (old ticket `#SBR8033B0`) |
| `502` from Caddy forever | `web` container down/wrong port | `docker compose ps`, `docker compose logs web`; confirm `127.0.0.1:8000` bind |
| Certificate error on `api.<DOMAIN>` | DNS not pointing here, or Cloudflare orange-cloud | `nslookup`; set record to **DNS only** |
| Container exits: `STORAGE_BACKEND must be 'r2' in production` | Phase 2.3 skipped | set `ALLOW_LOCAL_STORAGE=true` or configure R2 |
| Container exits: `CORS_ORIGINS must be set` / `LLM_PROVIDER must be set` | overlay `:?` guard, `.env` missing/empty | fix `/opt/careeros/.env`, `up -d` again |
| OOM kills / existing app restarts | RAM spike (build, Chromium, ollama) | confirm `LLM_PROVIDER` ≠ ollama; check swap on; `docker stats` |
| `docker pull` unauthenticated from GHCR | image private + no login on server | `docker login ghcr.io -u <user> -p <token>` once, or make image public |
| Login works locally but loops on Vercel | rewrite/cookie issue | confirm `BACKEND_URL` set in Vercel, redeploy, check DevTools cookies `Secure`/`SameSite` |
| CORS error in browser console | `CORS_ORIGINS` missing the Vercel origin | add `https://<VERCEL_URL>` + `https://app.<DOMAIN>`, restart `web` |
| `alembic` duplicate-migration errors on boot | entrypoint race (Phase 2.4) | apply option (b) |
| Vercel build fails on `output: "standalone"` | Next 14 + Vercel conflict | stop and ask — one-line conditional fix |
| Preview deploy can't reach API | `BACKEND_URL` not set for Preview env | add it to Preview environment vars |

---

## Cost summary

| Item | Cost |
|---|---|
| VPS `cx23` (already paid) | Tk 2,790/quarter |
| Domain | ~Tk 300–800 first year, then ~Tk 1,000–1,500/yr |
| Vercel Hobby | free |
| GitHub Actions | free (public repo; 2,000 min/mo private) |
| GHCR | free tier |
| Let's Encrypt (via Caddy) | free |
| Cloudflare R2 (only if Decision 3 = A) | free tier 10 GB |
| Cloudflare DNS | free |

---

## Appendix — command cheat sheet

```powershell
# Local
cd "D:\End to End projects\job apply\Job_apply_agent"
python -m pytest tests/test_prod_compose.py -q      # compose guards
git switch -c deploy/pipra-vercel origin/<DEFAULT>
```

```bash
# Server (ssh deploy@2.28.69.247)
cd /opt/careeros
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.pipra.yml"
$COMPOSE ps                      # status
$COMPOSE logs -f --tail 50 web   # logs
$COMPOSE up -d --build           # rebuild after code change (manual path)
free -h && df -h / && docker stats --no-stream   # resources
```

```powershell
# Verify from your machine
curl.exe -i https://api.<DOMAIN>/health
curl.exe -i https://app.<DOMAIN>
```
