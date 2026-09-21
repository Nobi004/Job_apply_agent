# Storage verification — REL-012

Branch: `chore/production-release-gates`. Docs-only task; no code changed,
no S3 built. All live-stack checks were exec-only (`docker compose exec`,
`docker volume inspect`) — no rebuild of `web`, no `down -v` on the live
project. No secrets appear in this file.

## 1. Compose mount proof (exec-only) — GO

Target: `app-data:/app/data` (`docker-compose.yml:92,189,236`).

Recorded outputs (2026-09-15, live `web` container, user `careeros`
`uid=999`):

```
$ docker compose exec -T web sh -c "df -h /app/data; touch /app/data/.wtest \
    && ls -l /app/data/.wtest && rm /app/data/.wtest; ls -ld data/resumes; pwd; whoami; id"
Filesystem      Size  Used Avail Use% Mounted on
/dev/sdd       1007G  9.4G  947G   1% /app/data
-rw-r--r-- 1 careeros careeros 0 Sep 15 05:53 /app/data/.wtest
drwxr-xr-x 4 careeros careeros 4096 Sep 14 18:21 data/resumes
/app
careeros
uid=999(careeros) gid=999(careeros) groups=999(careeros)

$ docker compose exec -T web sh -c 'mount | grep -F /app/data'
/dev/sdd on /app/data type ext4 (rw,relatime)

$ docker volume inspect job_apply_agent_app-data
"Name": "job_apply_agent_app-data", "Driver": "local",
"Scope": "local", "CreatedAt": "2026-09-14T01:43:37Z"
```

| Check | Result |
|---|---|
| Volume `job_apply_agent_app-data` mounted at `/app/data`, `rw` | PASS (`df` + `mount`) |
| Write/read/delete as the container user (`careeros`) | PASS (`.wtest` round-trip) |
| `DATA_ROOT` resolves under `/app/data` | PASS — `src/api/routes/resumes.py:26` `DATA_ROOT = Path("data") / "resumes"` with `WORKDIR /app` → `/app/data/resumes`; `ls -la data` ≡ `ls -la /app/data/` (identical inodes), probe file present |
| Live probe file intact, read as container user | PASS — `/app/data/resumes/3/5970f33c52254bc8be9240091d04777a.txt` sha256 `740d346b…3047`, matches Task 10 value |
| Backup scripts cover the mount | PASS — `scripts/backup.sh:39` streams `tar -czf - -C /app/data`; `scripts/restore.sh:53` extracts to `-C /app/data` (proven in `BACKUP_RESTORE.md`) |

**Verdict (Compose): GO** — resume/document storage is on a persistent
named volume, writable by the service user, and included in backup/restore.

## 2. Render disk verdict — NO-GO (release blocker for file features)

- `render.yaml` (58 lines, read 2026-09-15): **no `disk:` stanza**
  (grep for `disk` returns nothing). The `web` service defines no persistent
  disk; `RENDER_DEPLOY.md` likewise has no disk-attach step.
- Consequence: a Render web service without an attached disk has an
  **ephemeral filesystem** — anything written under `data/resumes`
  (relative `DATA_ROOT`, no `/app/data` mount on Render) is lost on every
  redeploy, restart, or spin-down. Resume/document features would silently
  lose user files on Render.

**Dashboard check (human's job, not done here):** Render dashboard →
`job-search-agent` web service → **Disks** section (left nav). If empty, no
persistent disk is attached. Note: Render disks require a paid instance
type (Starter or higher — already the case here) and one disk per service.

**Verdict (Render): NO-GO for resume/document features** until one of:

1. **Attach a Render persistent disk** (e.g. mount path `/app/data`, size
   ≥ 1 GB) and set the service so `DATA_ROOT` resolves under it; or
2. **Scope the Render release to non-file features** with an explicit
   user-facing warning that uploads are ephemeral; or
3. **Defer Render file support** — ship file features on Compose only.

Team decision required; documented here as input to the release gate.

## 3. Future interface sketch (post-release — NOT implemented)

```python
class StorageBackend(Protocol):          # post-release sketch only
    def save(self, user_id: int, name: str, data: bytes) -> str: ...
    def load(self, storage_path: str) -> bytes: ...
    def delete(self, storage_path: str) -> None: ...

class LocalPersistentStorage(StorageBackend): ...  # /app/data or disk
class S3CompatibleStorage(StorageBackend): ...     # object store, later
```

No code for this exists on this branch; it is a forward pointer only.
