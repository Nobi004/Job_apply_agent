#!/usr/bin/env bash
# REL-010 backup script — production release gates.
#
# Invocation (run from the repo root, in a POSIX/Linux shell with
# `docker compose` access — containers or CI Linux):
#
#   ./scripts/backup.sh [OUT_DIR]
#   PROJECT=myproject ./scripts/backup.sh [OUT_DIR]
#
# Design decision (see docs/release/BACKUP_RESTORE.md): this is a
# HOST-side orchestrator. It shells out to the right container for each
# artifact — `pg_dump` runs inside the `postgres` service container
# (the only image that ships PostgreSQL client tools), `tar` runs inside
# `web` (which mounts the `app-data` volume at /app/data). Two
# adaptations vs. the naive in-container form, both semantically
# identical: (1) `pg_dump --file=...` would land in the container's
# ephemeral filesystem, so the custom-format archive is streamed to
# stdout and redirected to the host file instead; (2) DATABASE_URL is
# reconstructed *inside* the postgres container from its own
# POSTGRES_PASSWORD (the same secret compose injects) — it never appears
# on the host command line and is never printed. The script never logs
# secrets.
set -euo pipefail

OUT="${1:-./backups/rel-$(date +%F)}"
mkdir -p "$OUT"

# PROJECT allowlist: the compose project name becomes container/volume
# prefixes, so reject anything that could escape into extra flags or words.
# (C2: previously `docker compose -p $PROJECT` expanded unquoted.)
case "${PROJECT:-}" in
  "") ;;
  -* | *[!A-Za-z0-9_-]*)
    echo "error: PROJECT may only contain [A-Za-z0-9_-] and must not start with '-' (got '${PROJECT}')" >&2
    exit 1
    ;;
esac

# Host-side compose wrapper: passes -p "$PROJECT" quoted on every call.
# No eval, no unquoted expansion, no $COMPOSE string variable.
compose() {
  if [ -n "${PROJECT:-}" ]; then
    docker compose -p "$PROJECT" "$@"
  else
    docker compose "$@"
  fi
}

# 1. Database: custom-format dump streamed out of the postgres container.
compose exec -T postgres sh -c 'exec pg_dump --format=custom "postgresql://careeros:$POSTGRES_PASSWORD@localhost:5432/careeros"' > "$OUT/db.dump"

# 2. Files: whole /app/data volume content as one tarball, streamed out of web.
compose exec -T web tar -czf - -C /app/data . > "$OUT/files.tgz"

# 3. Checksums + self-verify (fails the script if anything is corrupt).
(cd "$OUT" && sha256sum db.dump files.tgz > SHA256SUMS)
(cd "$OUT" && sha256sum -c SHA256SUMS)

echo "Backup written to $OUT (db.dump, files.tgz, SHA256SUMS)"
