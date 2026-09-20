# Persistence verification matrix — REL-009

Live Compose stack probe: seed → `docker compose restart` → verify →
`docker compose down` (volumes kept, **never** `-v`) + `up -d` → verify.
Branch: `chore/production-release-gates`. Stack left RUNNING.

Conventions: credentials were throwaway `persist-probe-*` addresses;
passwords/OTPs/tokens appear here only as placeholders — never real values.
Probe run: 2026-09-14 ~18:21–18:25 UTC (seed), restart + recreate verified
same evening, final re-verify 2026-09-15 ~00:25 UTC. All `docker compose`
commands run from the repo root.

## Seed (known state, recorded before any restart)

Seeded via API against the live stack (`POST /auth/register`, verify
shortcut via `psql UPDATE users SET email_verified_at`, `POST /auth/login`,
`POST /resumes` multipart, job via `psql INSERT INTO jobs_v2 ... RETURNING
id`, `POST /applications`):

| Entity | ID | Key attributes |
|---|---|---|
| user | 3 | `persist-probe-<ts>@example.com` (redacted), verified |
| resume | 2 | label `PersistProbe`, `role_tag=backend`, `parse_source=local`, `is_primary=false` |
| resume file | — | `data/resumes/3/5970f33c52254bc8be9240091d04777a.txt`, sha256 `740d346b203d6799de803937103efe770b70bd9984b492def0f1c8b4ed315047` (151 bytes) |
| job (`jobs_v2`) | 1 | `Persist Probe Dev` @ Acme |
| application (`applications_v2`) | 1 | `status=DISCOVERED`, `source_resume_id=2`, `job_id=1` |
| candidate profile | 3 | `user_id=3`, name `Persist Probe` |
| application event | 1 | `to_status=discovered`, `trigger=system`, `Application created` |
| application documents | 0 | empty set (no artifact attached — probe per brief is user+resume+application) |

Volumes present: `job_apply_agent_app-data` (mounted `/app/data` on
web/bot/scheduler), `job_apply_agent_postgres-data` (PG). Image
`WORKDIR /app`, so the CWD-relative upload root
(`src/api/routes/resumes.py` `DATA_ROOT = Path("data")/"resumes"`)
resolves to `/app/data/resumes` — confirmed empirically (file landed in
the mounted volume).

## Matrix (each cell: PASS = byte-identical re-query + re-hash)

| Data class | After `docker compose restart` | After `down` (keep vols) + `up -d` |
|---|---|---|
| PG data (`resumes` row id=2: sha256 `740d346b…3047`, `storage_path` unchanged) | PASS | PASS |
| Resume files (`/app/data/resumes/3/*` sha256 `740d346b…3047`, mtime/size unchanged) | PASS | PASS |
| Docs (`application_documents` count 0 → 0) | PASS | PASS |
| Events (`application_events` id=1, `to_status=discovered`, same `created_at`) | PASS | PASS |
| Candidate row (`candidate_profiles` id=3, same name/email) | PASS | PASS |
| Application row (`applications_v2` id=1, `DISCOVERED`, `source_resume_id=2`; `GET /applications/1` body identical incl. `created_at`) | PASS | PASS |
| Job row (`jobs_v2` id=1, same title/company) | PASS | PASS |
| Scheduler meta (no scheduler state seeded; `followup_schedules`/`search_runs` tables present in same PG volume; bot/scheduler `unhealthy` is the known non-gating status) | PASS (n/a, no delta) | PASS (n/a, no delta) |

API re-verification each round: `GET /resumes/2`, `GET /resumes`,
`GET /applications/1`, `GET /applications/1/events`,
`GET /applications/1/documents`, `GET /profile` — response bodies
identical across all three checkpoints (seed / post-restart /
post-recreate). A further API+PG+filesystem check ~6h later (2026-09-15
~00:25 UTC) still showed the same rows and the same file hash.

## Ephemeral-path audit (static analysis)

Searched `src/**/*.py` for file writers (`write_bytes`/`write_text`,
`os.replace`, `mkdir`, `sqlite:///`, `LOG_FILE`, `DATA_DIR`, upload
handlers) and resolved each base path against the container layout
(`WORKDIR /app`, `/app/data` volume):

- `src/api/routes/resumes.py` — `data/resumes/<uid>/` → `/app/data` ✅ (verified live)
- `src/config.py` `get_data_dir()` (+ `approval_queue.py` via it) — repo-root `data/` → `/app/data` ✅
- `src/apply/{renderer,resume_generator,cover_letter}.py` — repo-root `data/` → `/app/data` ✅
- `src/api/routes/applications.py` cover-letter output — repo-root `data/cover_letters` → `/app/data` ✅
- `src/learning/calibration.py` — `DATA_DIR` default repo-root `data/` → `/app/data` ✅
- `src/tracker/database.py` (`data/jobs.db`) — legacy module, unimported in live paths ✅ (no-op)
- `TokenManager`/`LLMCache` file backends — test-only, no live instantiation ✅
- `LOG_FILE` unset → stdout logging, no host file ✅
- No `*.db` files found in `/app` or `/app/data` — PG is the live store ✅

**No FAILs. No ephemeral-path writes found — no P0, no source fix needed
(docs-only per global constraints).** Two non-blocking hardening notes
(not changed in this task): (1) `resumes.py DATA_ROOT` is CWD-relative
and only correct because the image sets `WORKDIR /app` — anchoring it to
the repo root like the other writers would remove the fragility;
(2) `ResumeRenderer` writes a transient `resume.config.temp.js` next to
the repo root (ephemeral layer) but always deletes it in `finally`, moves
output into `/app/data`, and is currently unreferenced in live paths.

## Reproduce (without destroying data)

```sh
docker compose ps                       # web + postgres healthy
# ... seed per table above, record ids + sha256sum ...
docker compose restart                  # wait ~45s for healthy
# ... re-query rows + re-hash files, compare ...
docker compose down                     # WITHOUT -v — volumes kept
docker compose up -d                    # wait ~60s for healthy
# ... re-query rows + re-hash files, compare ...
```

Never run `docker compose down -v` — it destroys both volumes.
