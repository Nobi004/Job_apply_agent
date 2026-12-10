# Manual Deployment Guide — Backend on Pipra Host VPS, Frontend on Vercel

> **Style:** step-by-step, run everything yourself, in order.
> **Stop points:** every phase ends with a 🛑 **Checkpoint**. If a checkpoint does not match
> what this guide says, STOP and ask for help before continuing.
>
> ---
>
> ## ⚠️ AMENDMENT — 2026-12-10: Option A (no domain) + port shifts + new order
>
> These decisions were made during execution and **override the original guide text below**
> wherever they differ. The body has been updated to match; this box is the summary.
>
> | # | Decision | Final outcome |
> |---|---|---|
> | **1** | Domain | **NONE — Option A.** Vercel proxies `/api/*` **server-side** to `http://2.28.69.247:8080`. No DNS, no certificates, no domain purchase. Tradeoff accepted: the Vercel→VPS hop is **plaintext HTTP** (passwords/JWTs cross the internet unencrypted). If you later buy a domain, only the Caddyfile changes (add TLS). |
> | **2** | Frontend CD | **Vercel Git integration** (root directory `frontend/`), preview deploys per branch, production on `main`. |
> | **3** | Storage | **`STORAGE_BACKEND=local` + `ALLOW_LOCAL_STORAGE=true`** (escape hatch added to `src/config.py`, Phase 2). Cloudflare R2 deferred. |
> | **4** | Playwright/Chromium | **Not in the production image (v1).** ATS form filler runs its dict-based fallback. Revisit later (+~400 MB disk, ~500 MB RAM per browser). |
>
> **Port map (the existing app owns 80 and 8000 — never touch them):**
>
> | Port | Owner | Purpose |
> |---|---|---|
> | `0.0.0.0:80` | **existing app** (bare process, not Docker, answers 404 on unknown paths) | left alone |
> | `127.0.0.1:8000` | **existing app** | left alone |
> | `0.0.0.0:8080` | **Caddy (ours)** | public entry for the backend, plain HTTP |
> | `127.0.0.1:8010` | **our compose `web`** (host side) | Caddy forwards here |
> | container `:8000` | our FastAPI app | inside the container only — no conflict |
> | `22` | sshd | UFW allow |
>
> **Revised execution order** (frontend first — see rationale in Phase 4):
> **Phase 4′ (Vercel) → fix real URL in server `.env` → Phase 2 (repo changes) → Phase 3 (backend live) → E2E**
>
> **Status log:**
> - ✅ Phase 1 COMPLETE (2026-12-10): deploy key auth, UFW (22/80/443/8080), Docker 29.10.1, 4 GB swap, Caddy on `:8080`, `/opt/careeros/.env` created (600), external `502` proven from the internet (old ticket `#SBR8033B0` port-block concern resolved).
> - ⬜ Next: Phase 4′ Vercel → `.env` URL fix → Phase 2 → Phase 3.
>
> **Three lessons learned the hard way (don't repeat them):**
> 1. **Angle-bracket text in this guide is a placeholder.** `<DOMAIN>`, `PASTE_THE_LINE_FROM_STEP_3_HERE`, `example.com` must be replaced with your real value *before* pressing Enter. Pasting them literally broke Caddy and `authorized_keys` once each.
> 2. **Window discipline.** ```powershell blocks → local window (`PS C:\Users\User>`). ```bash blocks → server window (`root@famatex:~#`). `$env:USERPROFILE` only exists in PowerShell; the server's bash eats it and produces `:USERPROFILE\...`.
> 3. **A "successful" ssh can be a silent password fallback.** Prove key-only auth with:
>    `ssh -i "$env:USERPROFILE\.ssh\pipra_deploy" -o BatchMode=yes deploy@2.28.69.247 "whoami"` —
>    `BatchMode=yes` forbids passwords, so `Permission denied` means the key is rejected.
>    Diagnose deeper with `-v` (look for `Offering public key` followed by `Authentications that can continue`).
>
> ---
>
> **Target (Option A):**
>
> ```
> User ──► https://<project>.vercel.app        (Vercel — Next.js frontend, edge TLS)
>               │  rewrite /api/* ──► SERVER-SIDE proxy (plaintext, accepted risk)
>               ▼
>          http://2.28.69.247:8080  ──► Caddy :8080 (plain HTTP, no TLS)
>                                           │ 127.0.0.1:8010 (loopback)
>                                           ▼
>                              Docker compose on famatex VPS
>                              web · postgres · redis · bot · scheduler
>                              (frontend service DISABLED in this stack)
>                              + existing app untouched on :80 / :8000
> ```
>
> **Servers / accounts involved**
>
> | Thing | Value |
> |---|---|
> | VPS | `famatex` — `2.28.69.247` (IPv6 `2a01:4f8:1c16:975a::/64`), Ubuntu 24.04 (Hetzner-based), cx23: 2 vCPU / 4 GB / 40 GB |
> | Repo | `https://github.com/Nobi004/Job_apply_agent` |
> | Frontend | Vercel (root directory `frontend/`, URL assigned on first deploy) |
> | Your machine | Windows + PowerShell (OpenSSH client built in) |
>
> **Placeholders used below — replace everywhere:**
> `<project>` = your Vercel project name (provisional guess: `careeros`) ·
> `<VERCEL_URL>` = your assigned `*.vercel.app` URL (e.g. `careeros.vercel.app`) ·
> `<TAG>` = short git SHA (e.g. `a1b2c3d`)

---

## Phase 0 — Decide 4 things ✅ DECIDED (2026-12-10)

| # | Question | Decision |
|---|---|---|
| **1** | Domain | **No domain — Option A** (plain HTTP to IP, Vercel server-side proxy). |
| **2** | Frontend CD | **Vercel Git integration.** |
| **3** | File storage | **`local` + `ALLOW_LOCAL_STORAGE=true`** (code escape hatch in Phase 2.3). R2 later if needed. |
| **4** | Playwright/Chromium | **Not in image v1** — dict fallback in the form filler. |

Accounts in use: GitHub (`Nobi004`), Vercel, Azure **retired** (subscription deleted 2026-12 — not part of this plan).

### 0.1 Git state

```powershell
cd "D:\End to End projects\job apply\Job_apply_agent"
git status
git branch --show-current
git fetch origin
```

- Default branch is **`main`** — all CD triggers assume it.
- Current deployment work branch: **`deploy/pipra-vercel`** (already created — you are on it now).

🛑 **Checkpoint 0:** decisions above are accepted; your checkout is up to date with `origin/main`
(you'll do the Phase 2 work on `deploy/pipra-vercel`, branched from it).

---

## Phase 1 — One-time VPS provisioning ✅ COMPLETE (2026-12-10)

> Completed items below now show the values that were actually used.

### 1.1 Test inbound ports ✅ (resolved differently than planned)

The original `Test-NetConnection` test was inconclusive at this stage (nothing was
listening yet — a closed *and* a blocked port both report `False`). The definitive
proof came at checkpoint 1.9: a real HTTP request from your PC reached Caddy on
`:8080`. **Inbound ports are NOT blocked** — ticket `#SBR8033B0` does not apply today.

### 1.2 Deploy user + SSH key ✅

Done as written. Working setup:

- Key: `C:\Users\User\.ssh\pipra_deploy` (private, local) + `.pub` (public)
- Public key installed at `/home/deploy/.ssh/authorized_keys` (600, `deploy:deploy`)
- User `deploy` exists with groups `sudo,docker`
- **Verified key-only:** `ssh -i "$env:USERPROFILE\.ssh\pipra_deploy" -o BatchMode=yes deploy@2.28.69.247 "whoami"` → `deploy`

> ⚠️ Two failures happened here historically: the keygen was run in the **server** window
> (bash ate `$env`, fingerprint showed `root@famatex`), and the placeholder text
> `PASTE_THE_LINE_FROM_STEP_3_HERE` was written into `authorized_keys` instead of the real key.
> Both are fixed. If auth ever regresses, re-run the `authorized_keys` install with the real
> `.pub` line: `echo 'ssh-ed25519 AAAA... user@Mahmudun-Nobi' > /home/deploy/.ssh/authorized_keys`

### 1.3 Firewall (UFW) ✅

Final rule set on the server:

```bash
ufw allow OpenSSH
ufw allow 80/tcp      # existing app keeps serving on 80
ufw allow 443/tcp
ufw allow 8080/tcp    # ← OUR backend entry (added later for Option A)
ufw --force enable
ufw status
```

### 1.4 Docker ✅ — `Docker version 29.10.1` + compose plugin installed, `deploy` in `docker` group.

### 1.5 Swap ✅ — 4.0 Gi `/swapfile`, `vm.swappiness=10`, present in `/etc/fstab`.

### 1.6 Caddy ✅ installed — **reconfigured for Option A + occupied ports**

The original guide bound Caddy to `:80` with `api.<DOMAIN>` — both wrong now:
`<DOMAIN>` doesn't exist (Option A) **and port 80 belongs to your existing app**.
Final working config:

```bash
cat > /etc/caddy/Caddyfile <<'EOF'
:8080 {
    reverse_proxy 127.0.0.1:8010
}
EOF
systemctl enable caddy
systemctl restart caddy
systemctl is-active caddy
```

No hostname = **no certificate, no Let's Encrypt, no DNS** — plain HTTP by design.

> If Caddy ever fails with `subject does not qualify for certificate`, a literal
> `<DOMAIN>` placeholder is still in the file — that's Lesson #1.

### 1.7 DNS — ⛔ SKIPPED under Option A

No records to create. (If you later buy a domain: point `A → 2.28.69.247`,
revert this section to the original plan, and give Caddy a hostname.)

### 1.8 Server `.env` ✅ created — `chmod 600 /opt/careeros/.env` (761 bytes)

Final contents (secrets generated with `openssl rand`; **never paste this file back to anyone**):

```bash
mkdir -p /opt/careeros
POSTGRES_PASSWORD=$(openssl rand -hex 24)
JWT_SECRET_KEY=$(openssl rand -hex 32)
cat > /opt/careeros/.env <<EOF
# ── Core ──
ENVIRONMENT=production
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
JWT_SECRET_KEY=${JWT_SECRET_KEY}
ALLOW_LOCAL_STORAGE=true
STORAGE_BACKEND=local

# ── URLs (Option A — provisional until Phase 4′ gives the real Vercel URL) ──
FRONTEND_URL=https://careeros.vercel.app
CORS_ORIGINS=https://careeros.vercel.app,http://localhost:3000

# ── LLM ──
LLM_PROVIDER=openrouter
LLM_MODEL=
OPENROUTER_API_KEY=

# ── Google OAuth (empty = disabled until Phase 4) ──
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=https://careeros.vercel.app/api/auth/google/callback

# ── Optional ──
TELEGRAM_ENABLED=false
SENTRY_DSN=
BILLING_ENABLED=false
EOF
chmod 600 /opt/careeros/.env
ls -l /opt/careeros/.env
```

> **After Phase 4′ you must replace all three `careeros.vercel.app` values with your
> real `<VERCEL_URL>`** (FRONTEND_URL, CORS_ORIGINS, GOOGLE_REDIRECT_URI) — do it
> *before* the backend's first boot so there's no restart churn.

### 1.9 🛑 Checkpoint 1 — PASSED (2026-12-10)

From your local PowerShell:

```powershell
curl.exe -i http://2.28.69.247:8080/health
```

**Expected at this stage:** `HTTP/1.1 502 Bad Gateway` + `Server: Caddy` —
proves internet reachability → UFW → Caddy → loopback:8010 (empty, hence 502).

---

## Phase 2 — Repository changes for the Pipra target ⬜

All commands local, in `D:\End to End projects\job apply\Job_apply_agent`.

### 2.1 New overlay: `docker-compose.pipra.yml`

```powershell
notepad "D:\End to End projects\job apply\Job_apply_agent\docker-compose.pipra.yml"
```

Paste this entire file (**port 8010** — 8000 is taken by the existing app;
`ALLOW_LOCAL_STORAGE` must reach every service that loads `Settings`, or all three
crash-loop in production):

```yaml
# Pipra Host (famatex) overlay — Option A (no domain) + shifted ports.
# Usage: docker compose -f docker-compose.yml -f docker-compose.pipra.yml up -d
#
#  - frontend DISABLED (Vercel hosts it): profile never enabled on this host.
#  - web binds 127.0.0.1:8010 because ports 80 and 8000 are occupied by the
#    pre-existing app on this VPS. Host Caddy :8080 → 127.0.0.1:8010 → :8000.
#  - ALLOW_LOCAL_STORAGE passes Decision-3(b) through to every service that
#    loads Settings (web, bot, scheduler all crash without it in production).

services:
  frontend:
    profiles:
      - frontend-local

  web:
    ports:
      - "127.0.0.1:8010:8000"
    environment:
      - ENVIRONMENT=production
      - CORS_ORIGINS=${CORS_ORIGINS:?CORS_ORIGINS must be set}
      - FRONTEND_URL=${FRONTEND_URL:?FRONTEND_URL must be set}
      - LLM_PROVIDER=${LLM_PROVIDER:?LLM_PROVIDER must be set (openrouter)}
      - LOG_JSON=true
      - LOG_LEVEL=${LOG_LEVEL:-INFO}
      - STORAGE_BACKEND=${STORAGE_BACKEND:-local}
      - ALLOW_LOCAL_STORAGE=${ALLOW_LOCAL_STORAGE:-}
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
      - ALLOW_LOCAL_STORAGE=${ALLOW_LOCAL_STORAGE:-}
    image: ${WEB_IMAGE:-careeros-web:prod}
    deploy:
      replicas: 1
    labels:
      - "careeros.singleton=true"

  scheduler:
    environment:
      - ENVIRONMENT=production
      - LLM_PROVIDER=${LLM_PROVIDER:?LLM_PROVIDER must be set (openrouter)}
      - ALLOW_LOCAL_STORAGE=${ALLOW_LOCAL_STORAGE:-}
    image: ${WEB_IMAGE:-careeros-web:prod}
    deploy:
      replicas: 1
    labels:
      - "careeros.singleton=true"
```

### 2.2 Guard tests (required before CI in Phase 5, optional for the manual deploy)

- `tests/test_prod_compose.py` — add a case asserting: `frontend` has a profile,
  `web` binds `127.0.0.1:8010:8000`, and `LLM_PROVIDER`/`CORS_ORIGINS`/`FRONTEND_URL` use `:?` guards.
- `scripts/assert_single_scheduler.sh` — include the pipra overlay if it hardcodes filenames.

```powershell
python -m pytest tests/test_prod_compose.py -q
```

### 2.3 Decision 3 implementation — `src/config.py` escape hatch

Open `src\config.py`, find `validate_production_storage` (~line 166) and replace
**this exact block**:

```python
        if self.environment == "production":
            if self.storage_backend != "r2":
                raise ValueError("STORAGE_BACKEND must be 'r2' in production")
            missing = [
                alias
                for alias, val in (
                    ("R2_ACCOUNT_ID", self.r2_account_id),
                    ("R2_ACCESS_KEY_ID", self.r2_access_key_id),
                    ("R2_SECRET_ACCESS_KEY", self.r2_secret_access_key),
                    ("R2_BUCKET_NAME", self.r2_bucket_name),
                )
                if not val
            ]
            if missing:
                raise ValueError(f"missing required R2 config in production: {missing}")
        return self
```

**with this** (`import os` already exists at line 2):

```python
        if self.environment == "production":
            if self.storage_backend != "r2":
                if os.getenv("ALLOW_LOCAL_STORAGE") != "true":
                    raise ValueError(
                        "STORAGE_BACKEND must be 'r2' in production "
                        "(or set ALLOW_LOCAL_STORAGE=true for single-host deploys)"
                    )
            else:
                missing = [
                    alias
                    for alias, val in (
                        ("R2_ACCOUNT_ID", self.r2_account_id),
                        ("R2_ACCESS_KEY_ID", self.r2_access_key_id),
                        ("R2_SECRET_ACCESS_KEY", self.r2_secret_access_key),
                        ("R2_BUCKET_NAME", self.r2_bucket_name),
                    )
                    if not val
                ]
                if missing:
                    raise ValueError(f"missing required R2 config in production: {missing}")
        return self
```

Logic: production + local **without** the flag → still crashes (safety kept) ·
with `ALLOW_LOCAL_STORAGE=true` (our `.env`) → boots · production + R2 → unchanged strict checks.

⚠️ The `missing = [...]` block moves under `else:` — indentation matters.

### 2.4 Optional: stop the migration race

`entrypoint.sh` runs `alembic upgrade head` on every container start; `scheduler` only
waits for postgres/redis and can race `web`. Pick one:

- **(a)** Do nothing for v1 (web usually wins; alembic is fast).
- **(b) Preferred:** gate it —
  ```sh
  if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    echo "Running database migrations..."
    alembic upgrade head
  fi
  ```
  and set `RUN_MIGRATIONS=false` for `bot` + `scheduler` in `docker-compose.pipra.yml`.

### 2.5 Branch + commit + push

```powershell
cd "D:\End to End projects\job apply\Job_apply_agent"
git switch deploy/pipra-vercel     # branch already exists (created 2026-12-10) — do NOT use -c
git add docker-compose.pipra.yml src/config.py
git commit -m "deploy: pipra overlay (8080/8010, Option A) + local-storage escape hatch"
git push -u origin deploy/pipra-vercel
```

🛑 **Checkpoint 2:** push succeeded; `pytest tests/test_prod_compose.py -q` green (once 2.2 is done).

---

## Phase 3 — Manual backend deploy (prove it works before automating) ⬜

### 3.1 Get the source onto the server

`up -d --build` needs the **whole repo** (Dockerfile, `src/`, `frontend/`) — compose files
alone are not enough. The repo is **public** (verified 2026-12-10), so clone it on the server.
`/opt/careeros/.env` already exists and would block a clone into that directory — move it aside:

```bash
# server (root window)
command -v git >/dev/null || { apt-get update && apt-get install -y git; }
mv /opt/careeros/.env /root/careeros.env.keep
git clone -b deploy/pipra-vercel https://github.com/Nobi004/Job_apply_agent.git /opt/careeros
mv /root/careeros.env.keep /opt/careeros/.env
ls -l /opt/careeros/.env /opt/careeros/docker-compose.yml /opt/careeros/docker-compose.pipra.yml
```

✅ All three paths listed = ready. Checkpoint 2 must have passed first — the clone only
contains `docker-compose.pipra.yml` if Phase 2 was committed and pushed.

> **Fallback if the clone fails** (repo made private / no git): ship files from your PC —
> `scp docker-compose.yml docker-compose.pipra.yml deploy@2.28.69.247:/opt/careeros/` for the
> compose files, plus tar the source locally (`tar -czf src.tgz --exclude=.git .`), `scp` it,
> extract into `/opt/careeros/`. With CI/CD (Phase 6) the server stops building from source
> entirely — cloning is only for this manual first deploy.

### 3.2 Build and start

On the server (root window — `deploy` is in the docker group, but `/opt/careeros/.env`
is root-owned, so run as root):

```bash
cd /opt/careeros
docker compose -f docker-compose.yml -f docker-compose.pipra.yml up -d --build
```

- First build takes several minutes on 2 shared vCPU (Python deps + LibreOffice).
- `docker compose -f docker-compose.yml -f docker-compose.pipra.yml ps` —
  `web`, `postgres`, `redis` = `healthy` (bot/scheduler `running`).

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
curl.exe -i http://2.28.69.247:8080/health
```

- [ ] **`HTTP/1.1 200`** — the 502 from checkpoint 1.9 flips to 200. That's the whole chain alive.
- [ ] Migration tables exist (psql `\dt` non-empty).
- [ ] `free -h` still shows **≥ 1.5 GB available** beside your existing app.

### 3.4 CORS sanity check

The Vercel rewrite **strips the `/api` prefix** (`source: "/api/:path*"` →
`destination: ${BACKEND_URL}/:path*`), so the backend path is `/health`, not `/api/health`:

```powershell
curl.exe -i -X OPTIONS "http://2.28.69.247:8080/health" -H "Origin: https://<VERCEL_URL>" -H "Access-Control-Request-Method: GET"
```

- [ ] `access-control-allow-origin` echoes your Vercel origin.

> The browser itself is **same-origin** under the rewrite (it only ever talks to
> `https://<VERCEL_URL>/api/*`), so this header mainly matters for direct API callers
> (curl, mobile apps, the Telegram bot).

### 3.5 Smoke-test the API

`http://2.28.69.247:8080/docs` loads FastAPI Swagger (plain HTTP — fine for now;
users never see this URL under Option A).

### 3.6 🛑 Checkpoint 3

`/health` = 200 through Caddy from the internet · DB migrated · ≥1.5 GB RAM free ·
CORS headers present. **If any line fails: `docker compose ... logs <service>` and stop to ask.**

---

## Phase 4 — Frontend on Vercel 🔄 MOVED FIRST (Phase 4′)

> **Reordered 2026-12-10 — do this BEFORE Phases 2–3.** Reasons: (1) you learn the
> real `<VERCEL_URL>` so `.env` gets written once, (2) it surfaces any
> `output: "standalone"` build issue early, (3) `BACKEND_URL` is already known under
> Option A, so the backend doesn't need to exist yet.

### 4.1 Import the repo

1. **vercel.com → Add New → Project** → import `Nobi004/Job_apply_agent`.
2. **Root Directory:** `frontend`.
3. Framework auto-detects **Next.js**. Build command `next build`.
4. Set env vars before deploying (4.2).

### 4.2 Environment variables (Settings → Environment Variables, Production + Preview)

| Key | Value |
|---|---|
| `BACKEND_URL` | **`http://2.28.69.247:8080`** |
| `NEXT_PUBLIC_API_URL` | `/api` |
| `NEXT_PUBLIC_BILLING_ENABLED` | `false` |

> `BACKEND_URL` is **server-side only** — it powers the `/api/:path*` rewrite in
> `frontend/next.config.js`, so the browser only ever talks to
> `https://<VERCEL_URL>/api/*` (same-origin → no CORS, no cookie problems).
> The proxy hop Vercel→VPS is plaintext — the accepted Option A tradeoff.

### 4.3 First deploy

The **initial deployment starts automatically when the import finishes** (Vercel builds the
default branch `main`). From then on: any branch push → *Preview* deployment, merge to
`main` → *Production* (that's the Git integration from Decision 2, set up in Phase 7).

- [ ] Vercel build succeeds.
- 🛑 If the build fails on `output: "standalone"` — stop and ask; the fix is
  gating that line with `process.env.VERCEL`.

### 4.4 Note your URL

**Domains tab** → note the assigned URL (e.g. `careeros.vercel.app`, or a variant if
the name is taken). **No custom domain under Option A — the `.vercel.app` URL is final.**

### 4.5 Put the REAL URL into the server `.env` (before backend boot)

In the root window:

```bash
cd /opt/careeros
sed -i 's#https://careeros\.vercel\.app#https://<VERCEL_URL>#g' .env
grep -c '<VERCEL_URL>' .env    # expect 3
```

(Replace `<VERCEL_URL>` with your actual URL — e.g. `https://myapp.vercel.app`.
This updates `FRONTEND_URL`, `CORS_ORIGINS` and `GOOGLE_REDIRECT_URI` in one shot.)

### 4.6 External callbacks

| Where | Change to |
|---|---|
| Google Cloud Console → OAuth client → **Authorized redirect URIs** | `https://<VERCEL_URL>/api/auth/google/callback` |
| Server `.env` → `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | paste existing credentials (reuse the ones from the retired Azure setup) |
| Telegram webhook (if used) | `http://2.28.69.247:8080/...` (per your bot code) |
| After changing `.env`: | `docker compose -f docker-compose.yml -f docker-compose.pipra.yml up -d` |

### 4.7 End-to-end test (run LAST, after Phase 3)

Open `https://<VERCEL_URL>`:

- [ ] Register → logout → login (session survives refresh ← proves rewrite + cookies)
- [ ] Google login round trip
- [ ] Job search / dashboard loads data through `/api/*` → Vercel → VPS
- [ ] Telegram bot reply (if enabled)
- [ ] DevTools → Network: API calls show `https://<VERCEL_URL>/api/...` with **200**,
      no CORS errors in Console

### 4.8 🛑 Checkpoint 4

Full user journey works at `https://<VERCEL_URL>` with zero console errors.

---

## Phase 5 — CI (GitHub Actions) ⬜

Create `.github/workflows/ci.yml`:

```yaml
name: CI

on:
  push:
    branches: [main]                 # default branch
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

> Adjust `ruff`/`mypy`/`requirements-dev.txt` names to whatever the repo actually uses
> (check `pyproject.toml` / `requirements-dev.txt`).

- [ ] Open a PR → both jobs green. 🛑 If tests fail here that passed locally, stop and ask.

---

## Phase 6 — CD: backend to Pipra (GHCR + SSH) ⬜

**Pattern:** Actions builds → pushes to GHCR → SSHes to the VPS → pulls → migrates →
restarts → health gate → auto-rollback. The 2-vCPU VPS never builds (only pulls).

### 6.1 One-time: deploy script on the server

`/opt/careeros/deploy.sh` (as root — the `.env` is root-owned):

```bash
#!/usr/bin/env bash
set -euo pipefail
cd /opt/careeros

NEW_TAG="${1:?usage: deploy.sh <tag>}"
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.pipra.yml"
HEALTH_URL="http://127.0.0.1:8080/health"     # Option A: via Caddy on :8080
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

> **Also save this exact script as `deploy.sh` in the repo root locally**
> (`notepad "D:\End to End projects\job apply\Job_apply_agent\deploy.sh"`). CI's `scp` in 6.3
> ships the *repo* copy to the server, so both copies must be identical — commit it in 6.4.
> (`.env` is gitignored; `deploy.sh` is not.)

> Image name must be **lowercase** — GitHub Packages rejects `Nobi004/...`.
> The health gate uses **loopback :8080** so it doesn't depend on UFW/external routing.

### 6.2 One-time: GitHub secrets

Repo → **Settings → Secrets and variables → Actions**, in an **Environment** named
`production` (create it; optional required reviewer for manual approval):

| Secret | Value |
|---|---|
| `SSH_HOST` | `2.28.69.247` |
| `SSH_USER` | `deploy` |
| `SSH_PRIVATE_KEY` | full contents of `C:\Users\User\.ssh\pipra_deploy` (BEGIN/END lines included) |

`GITHUB_TOKEN` (for GHCR) is automatic.

### 6.3 Workflow: `.github/workflows/deploy-backend.yml`

```yaml
name: Deploy Backend (Pipra)

on:
  push:
    branches: [main]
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
            "sudo bash /opt/careeros/deploy.sh ${{ needs.build.outputs.tag }}"
```

> `.env` is **never** shipped by CI — it lives only on the server (root-owned, so the
> script runs via `sudo`). The health gate inside `deploy.sh` turns a bad deploy into a rollback.

### 6.4 Test the pipeline

```powershell
git add .github/workflows/ deploy.sh
git commit -m "ci: backend CD via GHCR + SSH with health gate and rollback"
git push
```

- [ ] Merge to `main` → build pushes image → deploy runs → workflow green.
- [ ] Server: `cat /opt/careeros/.prev_image` shows the new tag; `curl -i http://2.28.69.247:8080/health` = 200.
- [ ] (Once) Force a failure and confirm red run **and** automatic rollback, then revert.

🛑 **Checkpoint 6:** a push to `main` deploys unattended; a failing health check rolls back.

---

## Phase 7 — CD: frontend to Vercel ⬜

### 7.1 Option A (chosen) — Git integration

1. Vercel → Project → **Settings → Git** → connect `Nobi004/Job_apply_agent`.
2. **Production Branch** = `main`, **Root Directory** = `frontend`.
3. Every push → Preview deployment; merge to `main` → Production.

- [ ] Push a branch → preview URL appears; merge → production updates.

### 7.2 Option B (not chosen) — Vercel CLI in Actions

Only if you later want gated/order deploys:

```yaml
- name: Deploy to Vercel
  run: |
    npm i -g vercel@latest
    vercel pull --yes --environment=production --token=${{ secrets.VERCEL_TOKEN }}
    vercel build --prod --token=${{ secrets.VERCEL_TOKEN }}
    vercel deploy --prebuilt --prod --token=${{ secrets.VERCEL_TOKEN }}
```

Optionally gate it: `needs: [deploy-backend]`.

---

## Phase 8 — Hardening & operations ⬜

- [ ] **Backups** — Pipra panel → enable **Backups** (currently *not enabled*).
      Nightly off-site: adapt `scripts/backup.sh` + `backup_cron.sh` → `pg_dump` → R2/S3:
      ```bash
      crontab -e
      # 03:30 daily
      30 3 * * * cd /opt/careeros && ./scripts/backup.sh >> /var/log/careeros-backup.log 2>&1
      ```
      **Test `scripts/restore.sh` once for real.** Untested backups don't exist.
- [ ] **Disk hygiene** (40 GB fills with build cache):
      `( crontab -l 2>/dev/null; echo "0 4 * * * docker builder prune -f --keep-storage 3GB" ) | crontab -`
- [ ] **External health monitoring** — UptimeRobot (free) watching `http://2.28.69.247:8080/health`
      (5 min). *Note: plain HTTP — fine for a liveness check.*
- [ ] **Sentry** — set `SENTRY_DSN` in `/opt/careeros/.env`.
- [ ] **Log rotation** — already in base compose (10 MB × 3) ✓
- [ ] **Docs** — mark `AWS.md` / `AZURE_CICD.md` / `AZURE_FREE_DEMO.md` as superseded
      (Azure subscription was deleted 2026-12-10; both apps are NXDOMAIN).
- [ ] **Memory watch** after a week: `free -h && docker stats --no-stream`.
      If available RAM regularly < ~500 MB, reconsider bot/scheduler or plan upgrade.
- [ ] **Future: TLS** — buy a domain any time, then Caddyfile becomes
      `https://api.<domain> { reverse_proxy 127.0.0.1:8010 }` + UFW already has 443,
      and `BACKEND_URL` flips to `https://api.<domain>`. Nothing else changes.

---

## Phase 9 — Cutover & final verification checklist ⬜

| # | Check | Where | Expected |
|---|---|---|---|
| 1 | Frontend loads | `https://<VERCEL_URL>` | login page, no console errors |
| 2 | API healthy | `http://2.28.69.247:8080/health` | 200 |
| 3 | API docs | `http://2.28.69.247:8080/docs` | Swagger UI |
| 4 | Register/login/session refresh | browser | stays logged in |
| 5 | Google OAuth round trip | browser | returns to `<VERCEL_URL>` logged in |
| 6 | API traffic path | DevTools Network | calls go to `<VERCEL_URL>/api/*`, 200s |
| 7 | Job search + apply flow | app | results render; dict fallback for forms (Decision 4) |
| 8 | Telegram bot (if enabled) | phone | responds |
| 9 | CI green | GitHub Actions PR | both jobs pass |
| 10 | CD green | push to `main` | image built + deployed + health 200 |
| 11 | Rollback path | `deploy.sh` | tested once in 6.4 |
| 12 | Server headroom | `free -h` | ≥1.5 GB available, swap present |
| 13 | Backups | panel + cron log | enabled, one successful dump |
| 14 | Disk | `df -h /` | < 80% |
| 15 | Existing app unaffected | ports 80 / 127.0.0.1:8000 | still answering as before |
| 16 | `.env` has real URL | `grep -c vercel.app /opt/careeros/.env` | 3 matches of your real `<VERCEL_URL>` |

---

## Secrets & config matrix (where each secret lives)

| Secret | Server `.env` | GitHub Secrets | Vercel Env | External console |
|---|---|---|---|---|
| `POSTGRES_PASSWORD`, `JWT_SECRET_KEY` | ✅ | ❌ | ❌ | — |
| `OPENROUTER_API_KEY`, `LLM_*` | ✅ | ❌ | ❌ | OpenRouter |
| `SSH_PRIVATE_KEY` / `SSH_HOST` / `SSH_USER` | (key on server) | ✅ (Environment `production`) | ❌ | — |
| `BACKEND_URL`, `NEXT_PUBLIC_API_URL` | ❌ | ❌ | ✅ (`http://2.28.69.247:8080`) | — |
| `GOOGLE_CLIENT_ID/SECRET` | ✅ | ❌ | ❌ | Google Cloud Console (redirect → `https://<VERCEL_URL>/api/auth/google/callback`) |
| `TELEGRAM_BOT_TOKEN` | ✅ | ❌ | ❌ | BotFather |
| `ALLOW_LOCAL_STORAGE` | ✅ (`true`) | ❌ | ❌ | — |
| `R2_*` (only if Decision 3 flips to A) | — | ❌ | ❌ | Cloudflare |
| `GITHUB_TOKEN` | ❌ | automatic | ❌ | — |
| `VERCEL_TOKEN` (only Phase 7 Option B) | ❌ | ✅ | ❌ | Vercel |

**Rules:** `.env` is never committed (`.gitignore` covers it) · never pass secrets via
workflow `run:` echo · rotate `JWT_SECRET_KEY` if it ever leaks (logs everyone out) ·
**never paste `.env` contents into chat** — key names only.

---

## Troubleshooting quick reference

| Symptom | Likely cause | Fix |
|---|---|---|
| `curl :8080/health` → **404**, or Caddy `failed` with `address already in use` | your **existing app owns :80** | Caddyfile must bind `:8080`, not `:80` (Phase 1.6 final config) |
| Docker `port is already allocated` for 8000 | existing app owns `127.0.0.1:8000` | overlay must bind `127.0.0.1:8010:8000` (Phase 2.1) |
| Caddy: `subject does not qualify for certificate` | literal `<DOMAIN>` placeholder left in Caddyfile | Option A uses `:8080` with **no hostname** — no cert at all |
| `ssh ... Permission denied` despite `-i key` | placeholder in `authorized_keys`, wrong perms, or you're seeing password-fallback | `ssh -v` (look: offered → still can continue = rejected). Re-install real `.pub` line; verify with `BatchMode=yes` |
| ssh keygen output shows `:USERPROFILE\...` / fingerprint `root@famatex` | command ran in the **server** window | regenerate in local `PS C:\Users\User>` window |
| `-bash: type: ... not found` | PowerShell command run in bash | window discipline — see Lesson #2 |
| Container exits: `STORAGE_BACKEND must be 'r2' in production` | Phase 2.3 patch not applied, or `ALLOW_LOCAL_STORAGE` not `true` in `.env` | apply the patch; check `.env` |
| Container exits: `CORS_ORIGINS must be set` / `LLM_PROVIDER must be set` | overlay `:?` guard, `.env` missing/empty | fix `/opt/careeros/.env`, `up -d` again |
| OOM kills / existing app restarts | RAM spike (build, Chromium, ollama) | confirm `LLM_PROVIDER` ≠ ollama; swap present; `docker stats` |
| `docker pull` unauthenticated from GHCR | image private, no server login | `docker login ghcr.io` once, or make image public |
| Login works locally but loops on Vercel | rewrite/cookie issue | confirm `BACKEND_URL` set in Vercel, redeploy; DevTools cookies must be `Secure` |
| CORS error in browser console | `CORS_ORIGINS` missing the real `<VERCEL_URL>` | run the Phase 4.5 `sed`, restart `web` |
| `alembic` duplicate-migration errors on boot | entrypoint race (Phase 2.4) | apply option (b) |
| Vercel build fails on `output: "standalone"` | Next 14 + Vercel conflict | stop and ask — one-line conditional fix |
| Google login: `redirect_uri_mismatch` | console still has old Azure URI | update to `https://<VERCEL_URL>/api/auth/google/callback` |
| Azure commands → `SubscriptionNotFound` | **subscription deleted** (expired trial) | Azure is retired — this guide replaces it |

---

## Cost summary (Option A)

| Item | Cost |
|---|---|
| VPS `cx23` (already paid) | Tk 2,790/quarter |
| Domain | **Tk 0** (Option A — optional later, ~Tk 300–800/yr) |
| Vercel Hobby | free |
| GitHub Actions | free (public repo; 2,000 min/mo private) |
| GHCR | free tier |
| Certificates / DNS | none needed |
| Cloudflare R2 (only if Decision 3 flips) | free tier 10 GB |

---

## Appendix — command cheat sheet

```powershell
# LOCAL (PS C:\Users\User>)
cd "D:\End to End projects\job apply\Job_apply_agent"
python -m pytest tests/test_prod_compose.py -q
ssh -i "$env:USERPROFILE\.ssh\pipra_deploy" -o BatchMode=yes deploy@2.28.69.247 "whoami"   # key-auth test
curl.exe -i http://2.28.69.247:8080/health                                                  # 502 → 200
```

```bash
# SERVER (root@famatex:~#)
cd /opt/careeros
COMPOSE="docker compose -f docker-compose.yml -f docker-compose.pipra.yml"
$COMPOSE ps                          # status
$COMPOSE logs -f --tail 50 web       # logs
$COMPOSE up -d --build               # rebuild after code change (manual path)
systemctl status caddy               # proxy
free -h && df -h / && docker stats --no-stream   # resources
```

```powershell
# Verify from your machine
curl.exe -i http://2.28.69.247:8080/health   # backend through Caddy
curl.exe -i https://<VERCEL_URL>             # frontend
```

> **Window rule (Lesson #2):** ```powershell blocks → local window · ```bash blocks → server window.
