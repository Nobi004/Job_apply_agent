# Rollback procedure + production smoke checklist — REL-016 (PRE-RELEASE ONLY)

> **STATUS: NOT EXECUTED. No production deploy exists.**
> Release verdict is **NO-GO** (see `RC_PR.md`, `STAGING_LEDGER.md`).
> This document is **pre-release preparation only**: it must exist BEFORE any
> merge to `main`, tag, or deploy, and is executed by a human (release captain)
> only after explicit approval. **NO merge, NO tag, NO deploy was performed
> by automation.**

Branch: `chore/production-release-gates` (HEAD `421caf8` at time of writing).
Reference SHAs (recorded 2026-09-15 — re-verify at release time, do not trust
stale SHAs):

- `develop`: `c9b3f49` ("fix(auth): pin cryptography for RS256 Google ID-token
  verify + oauth tests")
- `main` (pre-release): `846cc9c`
- hardening branch: `421caf8` (`docs(release): RC evidence bundle with NO-GO
  verdict and human action list`)

Sequencing (binding, from `RC_PR.md` §1): step 1 is hardening →
`develop` (feature-bearing — review resume-library code as features), and only
after that merge + green CI on `develop` is step 2 (`develop` → `main`, the
true RC) even openable. Rollback targets below refer to the **pre-release
`main` SHA / tag recorded in §1 at deploy time**.

Consumes: `scripts/backup.sh` / `scripts/restore.sh` + `BACKUP_RESTORE.md`
(Task 11 proof); `STAGING_E2E_SCRIPT.md` journey order; `RC_PR.md` sequencing.

Conventions: no secrets appear in this file. Tokens, keys, and OTP codes
appear ONLY as placeholders (`<token>`, `<password>`, `<otp-code>`). Never
print or paste real values into transcripts. Before sharing any transcript,
grep for `eyJ` (JWT) and for `sk-` / `key=`.

---

## 1. Pre-release snapshot (do this BEFORE merge/deploy — no exceptions)

1. **Record the rollback target.**
   ```sh
   git rev-parse main                # expect the pre-release main SHA
   git tag --list | tail -5          # expect current release tag (repo at v7.0.1)
   ```
   Write down: pre-release `main` SHA = __________; previous tag = __________;
   new release tag = __________ (e.g. `v7.1.0-rc.1` → `v7.1.0` per plan).
   The release tag is created only post-approval (§5 scope — NOT done here).

2. **Stop writers, then take a fresh backup** (writer-stop caveat from Task 11:
   `restore.sh` does NOT stop writer services itself — stop `web`/`bot`/
   `scheduler` before any production restore, and likewise quiesce writers
   before the pre-release backup so the snapshot is consistent):
   ```sh
   docker compose stop web bot scheduler   # Compose target
   ./scripts/backup.sh ./backups/rel-PROD-<YYYY-MM-DD>
   ```
   Expected output: `Backup written to ./backups/rel-PROD-<YYYY-MM-DD>
   (db.dump, files.tgz, SHA256SUMS)` preceded by `db.dump: OK` /
   `files.tgz: OK` (self-verify `sha256sum -c` passed).
   Record: backup dir = __________; `SHA256SUMS` hashes = __________.
   Restart writers after the backup verifies:
   ```sh
   docker compose start web bot scheduler
   docker compose ps                # web + postgres must be healthy
   ```
   (Gate only on `web` + `postgres`; `bot`/`scheduler` `unhealthy` is a known
   non-gating healthcheck artifact — see `COMPOSE_E2E_TRANSCRIPT.md`.)

3. **Ship the backup off-host.** `backups/` is git-ignored (`*.dump` too) and
   must be copied to durable storage by the release pipeline — never commit
   it. Retention/rotation and off-host copies are out of scope for the scripts
   (Task 11 residual) — the release captain owns them: keep at minimum the
   pre-release snapshot until the release burn-in window (§6) is clean, plus
   whatever the team's backup-retention policy requires.

4. **Render target:** Render's managed DB (`job-search-db`) has its own
   snapshot mechanism — take a Render DB backup/snapshot from the dashboard
   before deploy AND keep the Compose-style `db.dump`/`files.tgz` if file
   features are in scope. Note: `render.yaml` currently defines **no disk**
   (Render NO-GO for file features, see `STORAGE.md`) — if Render serves
   uploads without a disk attached, there is nothing durable to snapshot for
   files; resolve the disk decision before release.

## 2. Migration policy: forward-fix, never rewrite history

- **Never rewrite migration history.** Alembic is at a single head
  (`59bda3d505e9`); production moves only via `alembic upgrade head`
  (Compose entrypoint and Render `startCommand` both run it).
- **No reverse (downgrade) migration on production** unless that exact
  downgrade has been proven safe on a throwaway copy first. The default on a
  bad release is **redeploy previous code + restore the pre-release snapshot**
  (§3/§4), NOT `alembic downgrade`.
- If a schema fix is needed, ship a **new forward migration** on the
  hardening → `develop` path with CI green — never `--amend` a migration that
  has touched staging/prod.

## 3. Render rollback

1. Render dashboard → `job-search-agent` service → **Deploys** → select the
   deploy for the recorded pre-release commit/tag → **Redeploy** (or
   `Rollback to this deploy` if the UI offers it).
2. Confirm health: `GET https://<render-host>/health` → 200
   `{"status":"ok",...}`; `GET https://<render-host>/ready` → 200.
3. If the bad release wrote data that must be unwound AND a Render DB snapshot
   exists: restore the snapshot from the Render dashboard (managed restore —
   do NOT run `scripts/restore.sh` against the managed DB), then verify §7
   smoke. Prefer redeploy-only if the data written by the bad release is
   known-good; restore only on data corruption/loss.
4. Watch deploy + runtime logs in the dashboard for the burn-in window (§6).

## 4. Compose (VPS) rollback

1. **Stop writers first** (mandatory — Task 11 residual):
   ```sh
   docker compose stop web bot scheduler
   ```
2. **Check out the previous SHA** (the recorded pre-release `main` SHA or tag)
   and rebuild/restart:
   ```sh
   git rev-parse HEAD                # record the bad SHA first: __________
   git checkout <pre-release-main-SHA-or-tag>
   docker compose up -d --build
   docker compose ps                 # web + postgres must be healthy
   docker compose exec web alembic current   # expect the pre-release head
   ```
3. **Restore data only if needed** (corruption/loss — otherwise skip; a pure
   code rollback needs no restore):
   ```sh
   ./scripts/restore.sh ./backups/rel-PROD-<YYYY-MM-DD>
   ```
   Expected tail: `alembic current` → head revision, then
   `Restore from ./backups/rel-PROD-<YYYY-MM-DD> complete`.
   DANGER: default `PROJECT` (unset) targets the LIVE project — the script
   warns; double-check the target. Never `docker compose down -v` on live
   (destroys `app-data` + `postgres-data`); that command is only ever valid
   against a throwaway `-p <name>` project (see `BACKUP_RESTORE.md` §7).
   Windows operators: run from Git Bash with `MSYS_NO_PATHCONV=1`.
4. Restart writers and verify:
   ```sh
   docker compose start web bot scheduler
   docker compose ps
   ```

## 5. Expected data-loss window

- **Zero data loss** if (a) the pre-release snapshot (§1) was taken fresh
  after quiescing writers, AND (b) the rollback is code-only (redeploy
  previous SHA, no restore) — no committed writes are unwound.
- **Loss window = writes accepted by the bad release** if a DB/files restore
  is executed: every write between the snapshot time and the restore is
  discarded by design. Record snapshot time = __________ and bad-release
  deploy time = __________ so the window is explicit.
- **Writer-stop caveat (Task 11):** restoring while `web`/`bot`/`scheduler`
  are still writing can interleave new writes with `pg_restore`/tar extract
  and corrupt the result — writer-stop (§4 step 1) is what keeps the "zero if
  backup fresh" statement true. A restore taken without writer-stop has an
  unbounded loss/corruption window and must not be called clean.

## 6. Trigger criteria (no improvisation)

- Post-deploy smoke (§7) or the 30–60 min log watch (§8) shows ANY failure:
  execute this rollback plan exactly as written — redeploy previous SHA/tag
  first, restore only on data corruption/loss (§4 step 3 / §3 step 3).
- Do NOT improvise: no ad-hoc `downgrade`, no manual row edits, no
  `down -v` on live, no unreviewed hotfix pushed straight to production.
  A fix goes through hardening → `develop` → `main` with CI green.
- Escalate: release captain owns the call; record verdict (ROLLBACK EXECUTED
  vs FORWARD-FIX) with timestamps in the release transcript.

## 7. Post-rollback smoke checklist (same gates as §8, abbreviated)

Run in order; every step must PASS before declaring the rollback good
(expected outputs mirror the deploy smoke):

1. Health: `GET /health` → 200 `{"status":"ok",...}`; `GET /ready` → 200;
   `GET /version` → 200 with the PREVIOUS version string.
2. Auth: register (fresh email) → 201; verify/OTP path → 200; login → 200.
3. DB read: previously known rows present (record probe ids/hashes from §1:
   users/resumes/jobs/applications counts match snapshot notes).
4. Resume download: `GET /resumes/<id>` → 200 and stored file re-reads with
   the snapshot `sha256sum`.
5. Scheduler tick: `docker compose logs scheduler --tail=50` (Compose) or
   cron run history (Render) shows a successful tick within ~5 min and no new
   exception block.

---

## 8. PROD SMOKE — post-deploy verification (NOT EXECUTED)

> **NOT EXECUTED — no production deploy exists.** Run post-approval only, in
> the journey order below (binding — same order as `STAGING_E2E_SCRIPT.md`).
> `BASE` = production web URL. POSIX `curl` assumed (`curl.exe` on
> PowerShell). Redact tokens (`eyJ`) before sharing.

```sh
BASE=https://<prod-host>
curl -s $BASE/health                      # expect 200 {"status":"ok",...}
curl -s $BASE/ready                       # expect 200 {"status":"ready",...}
curl -s $BASE/version                     # expect 200, version == new release tag

EMAIL="smoke-$(date +%s)@example.com"
curl -s -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"username\":\"smoke\",\"password\":\"<password>\",\"full_name\":\"Smoke User\"}"
# expect 201 {access_token, user:{id,email}, candidate_id}; TOKEN=<access_token>
curl -s -X POST $BASE/auth/resend -H "Authorization: Bearer $TOKEN"
# expect 200 {"detail":"Verification code sent"}
curl -s -X POST $BASE/auth/verify \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"code":"<otp-code>"}'              # expect 200 {"detail":"Email verified"}
curl -s -X POST $BASE/auth/login \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"<password>\"}"
# expect 200 with fresh access_token; refresh TOKEN

curl -s $BASE/profile -H "Authorization: Bearer $TOKEN"
# expect 200, "email" == $EMAIL            (DB write/read gate)

curl -s https://<frontend-host>/          # expect 200, app loads (frontend gate)

curl -s -X POST $BASE/resumes \
  -H "Authorization: Bearer $TOKEN" \
  -F 'file=@/tmp/smoke-resume.txt;type=text/plain' -F 'label=Backend' -F 'role_tag=backend'
# expect 201 {id, role_tag:"backend", parsed:{...}}; RESUME_ID=<id>   (upload gate)
curl -s $BASE/resumes/$RESUME_ID -H "Authorization: Bearer $TOKEN"
# expect 200, "id" == $RESUME_ID           (download gate)
# persistent file re-read: stored bytes sha256 == uploaded bytes sha256

curl -s -X POST $BASE/resumes/$RESUME_ID/confirm \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"fields":{"skills":["Python"]},"mark_primary":true}'
# expect 200 {"merged":...}                (confirm-import gate)
curl -s -X PATCH $BASE/resumes/$RESUME_ID/primary -H "Authorization: Bearer $TOKEN"
# expect 200 {"is_primary":true,...}

# job + ATS + application workflow (app-workflow gate):
# create/seed job per STAGING_E2E_SCRIPT.md §9, then:
curl -s -X POST $BASE/ats/check \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"resume_id\":$RESUME_ID,\"jd_text\":\"Senior Python backend role requiring Python, SQL, and Docker.\"}"
# expect 200, 0 <= score <= 100
curl -s "$BASE/applications/recommend-resume?job_id=$JOB_ID" -H "Authorization: Bearer $TOKEN"
# expect 200 {"resume_id":$RESUME_ID,"score":<number>}
curl -s -X POST $BASE/applications \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"job_id\":$JOB_ID,\"resume_id\":$RESUME_ID,\"notes\":\"prod smoke\"}"
# expect 201 {id, status:"discovered",...}; APP_ID=<id>
curl -s -X PATCH $BASE/applications/$APP_ID/status \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"status":"qualified","trigger":"user_action"}'
# expect 200 {"status":"qualified",...}

# OpenRouter call gate (LLM_PROVIDER=openrouter, key configured — REL-011):
# resume parse above must show server-side parse output (not an explicit-LLM
# error), and no "using fallback"-only surprise beyond the accepted local-
# parser fallback; any 4xx/startup-error mentioning OPENROUTER_API_KEY ==
# FAIL (fail-fast must trigger, not silent ollama default).
# Backend check: logs contain no secret values (grep -i "sk-\|key=" → no hits).

# scheduler tick gate: within ~5 min of deploy, scheduler/cron logs show a
# successful tick and no new exception block
#   Compose: docker compose logs scheduler --tail=50
#   Render: cron service run history shows success for daily-job-search
```

**Log-watch (30–60 min after deploy, mandatory):** tail `web` (+ `scheduler`
on Compose; dashboard logs on Render) and confirm: zero 5xx (`Request
completed` at ERROR), zero `Unhandled exception`, zero `Scheduler tick
failed` / `Search failed for user`, zero `DATABASE_URL`/`OPENROUTER_API_KEY`
fail-fast errors, zero CORS blocks on the frontend origin. Where to look is
documented in `OBSERVABILITY.md` §9 (manual-log runbook applies until Sentry
GAP-1 closes). Any failure → §6 trigger: execute rollback, no improvisation.
Record the smoke transcript + log-watch notes with the release tag before
declaring the release good.
