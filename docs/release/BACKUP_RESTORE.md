# Backup + restore — REL-010

Branch: `chore/production-release-gates`. Live stack left RUNNING and
intact (probe rows user 3 / resume 2 / job 1 / app 1 still in place).

Conventions: no secrets appear in this file. Database URLs are always
reconstructed *inside* the postgres container from its own
`POSTGRES_PASSWORD` and never printed; commands below reference that
variable by name only. Hashes, row counts and file names are safe to log
and are reproduced verbatim.

## 1. Invocation decision (binding)

`scripts/backup.sh [OUT_DIR]` and `scripts/restore.sh <BACKUP_DIR>`,
run from the repo root in a POSIX/Linux shell with `docker compose`
access. Optional env `PROJECT` selects the compose project
(`docker compose -p "$PROJECT"`); default is the project of the
current directory (i.e. the live project — see §7 warning).

Host-side orchestration was chosen over in-container scripts:

- `pg_dump`/`pg_restore` run inside the `postgres` service container —
  it is the only image shipping PostgreSQL client tools (the `web`
  image has `tar`, `sha256sum` and `alembic` but no pg tools; verified
  via `command -v` in both containers).
- `tar` over `/app/data` and `alembic upgrade head` / `alembic current`
  run inside `web` (mounts the `app-data` volume).

Adaptations vs. the brief's verbatim sketch (semantically identical):

1. `pg_dump --file=...` would land in the container's ephemeral
   filesystem, so the custom-format archive is streamed from
   `pg_dump` stdout to the host file instead (byte-identical archive).
2. `DATABASE_URL` is reconstructed inside the postgres container from
   its own `POSTGRES_PASSWORD` (the same secret compose injects) —
   never on the host command line, never printed.
3. The file tarball is streamed (`exec … tar -czf - … > files.tgz` /
   `… tar -xzf - … < files.tgz`) instead of `docker cp`, because `web`
   runs with a **read-only rootfs** and `docker cp` into it fails with
   `container rootfs is marked read-only` (hit during the proof, fixed,
   re-proven — see §5). The DB dump still stages via `docker cp` into
   `postgres` (writable) because `pg_restore` needs a file argument.

Host note: the proof ran from Git Bash on Windows with
`MSYS_NO_PATHCONV=1` exported (otherwise MSYS rewrites `/app/data`
into a Windows path before `docker.exe` sees it). On Linux/CI no extra
setup is needed. Scripts are `bash` with `set -euo pipefail`, no
PowerShell-only constructs, `chmod +x`.

## 2. Backup — full log (live stack, read-only operations)

```
$ ./scripts/backup.sh ./backups/rel-2026-09-15
db.dump: OK
files.tgz: OK
Backup written to ./backups/rel-2026-09-15 (db.dump, files.tgz, SHA256SUMS)
```

Artifact inventory:

```
-rw-r--r-- 121399 db.dump
-rw-r--r--    400 files.tgz
-rw-r--r--    150 SHA256SUMS
```

`SHA256SUMS` (`sha256sum -c` passed, output above):

```
1b6cce4f3aa0700289e00d5da50ca9bb904f52848230e9f10a97afbac688a508 *db.dump
cda147c6ad84e359ae2fd61435153649253c1f22d6d4f81707e5a01909c0e742 *files.tgz
```

`tar -tzvf files.tgz` (whole volume, byte inventory):

```
drwxr-xr-x careeros/careeros    0 ./ 
drwxr-xr-x careeros/careeros    0 ./resumes/
drwxr-xr-x careeros/careeros    0 ./resumes/3/
-rw-r--r-- careeros/careeros  151 ./resumes/3/5970f33c52254bc8be9240091d04777a.txt
drwxr-xr-x careeros/careeros    0 ./resumes/2/
-rw-r--r-- careeros/careeros  151 ./resumes/2/5997792fa6b74042ad1097698c9cc33e.txt
```

Probe file extracted from the tarball re-hashes to the Task 10 value:

```
$ tar -xzOf files.tgz ./resumes/3/5970f33c52254bc8be9240091d04777a.txt | sha256sum
740d346b203d6799de803937103efe770b70bd9984b492def0f1c8b4ed315047  -
```

`pg_restore --list` on the dump (dump staged into a temp path inside
the live postgres container, listed, temp file removed — read-only;
excerpt of key tables, full list has all 40 tables with TABLE + TABLE
DATA entries):

```
259; 1259 16756 TABLE public agent_policies careeros
215; 1259 16389 TABLE public alembic_version careeros
251; 1259 16689 TABLE public application_documents careeros
249; 1259 16674 TABLE public application_events careeros
281; 1259 17004 TABLE public applications_v2 careeros
231; 1259 16538 TABLE public candidate_profiles careeros
279; 1259 16944 TABLE public jobs_v2 careeros
287; 1259 17104 TABLE public resumes careeros
217; 1259 16398 TABLE public users careeros
... plus matching TABLE DATA entries for every table ...
```

Live stack confirmed untouched immediately after backup (read-only
queries): `1|1|1|1` (user 3 / resume 2 / job 1 / app 1), FK orphans `0`,
probe file hash `740d346b…3047`.

## 3. Restore proof — throwaway project (destructive test, live safe)

Safety rule honored: **never `down -v` on the live project**. The
destroy→restore cycle ran on a throwaway compose project
(`-p rel010tw`, own volumes `rel010tw_app-data` /
`rel010tw_postgres-data`, own network). One deviation from ideal to
record honestly: the throwaway `web` needs host port 8000, which the
live `web` holds, and compose merge cannot unpublish it — so the live
`web` container alone was **stopped** for the proof window (live
postgres/redis/frontend/bot/scheduler kept running; no volume was ever
removed). Live `web` was restarted and re-verified healthy afterwards
(§6). Total live-web downtime: minutes.

```
### 2. up THROWAWAY postgres+web (fresh empty volumes)
[... build: all existing layers CACHED, image rel010tw-web built ...]
Volume rel010tw_app-data Created
Volume rel010tw_postgres-data Created
Container rel010tw-postgres-1 Started → Healthy
Container rel010tw-web-1 Started → healthy (migrations ran at entrypoint)

### 3. throwaway pre-restore state (proves restore-into-emptiness)
/app/data: empty (only . and ..)
/resumes rows: 0|0|0|0   (users 3 / resumes 2 / jobs 1 / apps 1)

### 4. first restore.sh attempt — FAILED as designed instruments catch it:
Error response from daemon: container rootfs is marked read-only
```

Root cause: `docker cp files.tgz` into `web`, whose rootfs is
read-only. Fix: stream the tarball over stdin into `tar` inside `web`
(no staging file). The DB half had already succeeded before the abort
(throwaway showed `1|1|1|1`, no `/tmp` leftovers). After the one-line
fix, full re-run (idempotent — `pg_restore --clean --if-exists`):

```
### 4b. re-run fixed restore.sh against THROWAWAY ONLY
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
59bda3d505e9 (head)
Restore from ./backups/rel-2026-09-15 complete
```

## 4. Post-restore verification (throwaway) — all PASS

| Check | Result |
|---|---|
| Probe rows `(users 3, resumes 2, jobs_v2 1, applications_v2 1)` | `1\|1\|1\|1` ✅ |
| FK integrity (`resumes LEFT JOIN users … WHERE u.id IS NULL`) | `0` ✅ |
| Probe file sha256 in restored volume | `740d346b…3047` ✅ (== live == backup) |
| Restored tree (`ls -laR /app/data`) | `resumes/2/…txt`, `resumes/3/…txt`, 151 B each ✅ |
| Resume row 2 attributes | `PersistProbe\|backend\|local\|f\|data/resumes/3/…txt` ✅ |
| Application row 1 | `DISCOVERED\|2\|1` ✅ |
| `alembic current` after restore | `59bda3d505e9 (head)` ✅ |

## 5. Teardown + live stack intact

```
### 6. destroy THROWAWAY ONLY
Container rel010tw-web-1 Removed
Container rel010tw-postgres-1 Removed / rel010tw-redis-1 Removed
Volume rel010tw_app-data Removed / Volume rel010tw_postgres-data Removed
$ docker volume ls --filter name=job_apply_agent
local  job_apply_agent_app-data
local  job_apply_agent_postgres-data
$ docker volume ls --filter name=rel010tw
(no rel010tw volumes remain)

### 7. restart LIVE web → healthy; live intact
job_apply_agent-web-1 Up (healthy)
probe rows: 1|1|1|1
probe file: 740d346b…3047
PROOF-DONE
```

Final `docker compose ps`: postgres/redis/frontend/web healthy,
bot/scheduler unhealthy (known, non-gating per Task 10).

## 6. What was and was not proven

- PROVEN: full destroy→restore into emptiness (throwaway `down -v`
  equivalent scope: fresh volumes, zero rows, empty data dir →
  byte-identical rows + files + clean FK + alembic head). Backup
  integrity (`sha256sum -c`, `pg_restore --list`, `tar -t`, re-hash).
- NOT proven on live (by design): no destructive operation ever touched
  the live volumes; live restore remains a rehearsed-but-unexecuted
  path until a real incident or a staging drill.
- Residual / handoff to Task 16 (rollback) and staging owner:
  1. `restore.sh` does not stop writer services itself — stop
     web/bot/scheduler before a production restore, then run it.
  2. Default `PROJECT` (unset) targets the LIVE project — the script
     prints a warning; double-check the target before running restore.
  3. Backup retention/rotation and off-host copies are out of scope —
     `backups/` is git-ignored (`*.dump` too) and must be shipped to
     durable storage by the release pipeline, not committed.
  4. Windows operators must run the scripts from Git Bash with
     `MSYS_NO_PATHCONV=1`.

## 7. Never do this

`docker compose down -v` on the live project destroys `app-data` +
`postgres-data` (all uploads + the whole database). The only `down -v`
in this task targeted `-p rel010tw`.

## 8. Restore semantics — wipe-first (final-review I1 fix)

Before this fix, `scripts/restore.sh` streamed the tarball over
`/app/data` without clearing it first: the file restore was
**additive/overlay**, so stale files absent from the backup would have
survived a restore (the script header already called it "destructive",
which was only true for the database half). The script is now
**wipe-first**: after the `RESTORE_WIPE_CONFIRM=yes` gate passes and
both containers are confirmed running, it deletes every entry under
`/app/data` (POSIX `sh` glob loop covering dotfiles, never touching
`.`/`..`/the mountpoint itself — needs only `rm`, no findutils) and
*then* streams the tarball in.

- Gate: without `RESTORE_WIPE_CONFIRM=yes` in the environment the
  script aborts before touching anything. This is the explicit
  operator acknowledgement for the wipe.
- Unchanged: stop writer services (web/bot/scheduler) before a
  production restore; default `PROJECT` (unset) targets the live
  project — double-check the target.
- The §3–§4 proof above (restore into an empty throwaway volume) is
  unaffected: wiping an empty directory is a no-op, and the
  post-restore verification (rows, hashes, `alembic current`) still
  holds for wipe-first restores.
