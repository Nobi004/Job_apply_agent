#!/usr/bin/env bash
# REL-010 restore script — production release gates.
#
# Invocation (run from the repo root, in a POSIX/Linux shell with
# `docker compose` access — containers or CI Linux):
#
#   ./scripts/restore.sh <BACKUP_DIR>
#   PROJECT=myproject ./scripts/restore.sh <BACKUP_DIR>
#
# Design decision (see docs/release/BACKUP_RESTORE.md): host-side
# orchestrator mirroring scripts/backup.sh. The dump is staged into the
# postgres container with `docker cp` and restored there; the file
# tarball is streamed over stdin straight into `tar` inside `web` (web
# runs with a read-only rootfs, so `docker cp` cannot land files there).
# DATABASE_URL is
# reconstructed *inside* the postgres container from its own
# POSTGRES_PASSWORD — it never appears on the host command line and is
# never printed. The script never logs secrets.
#
# WARNING: destructive — replaces the target compose project's database
# and /app/data contents. Never point PROJECT at the live project except
# in a real disaster (see Task 16 rollback). Stop writer services before
# restoring in production.
set -euo pipefail

IN="${1:?usage: scripts/restore.sh <backup-dir>}"
test -f "$IN/db.dump" || { echo "missing: $IN/db.dump" >&2; exit 1; }
test -f "$IN/files.tgz" || { echo "missing: $IN/files.tgz" >&2; exit 1; }

COMPOSE="docker compose"
if [ "${PROJECT:-}" != "" ]; then
    COMPOSE="docker compose -p $PROJECT"
fi

# shellcheck disable=SC2086
PGCID="$($COMPOSE ps -q postgres)"
# shellcheck disable=SC2086
WEBCID="$($COMPOSE ps -q web)"
[ -n "$PGCID" ] || { echo "postgres container is not running" >&2; exit 1; }
[ -n "$WEBCID" ] || { echo "web container is not running" >&2; exit 1; }

# 1. Database: stage the dump inside postgres, restore, clean up.
docker cp "$IN/db.dump" "$PGCID:/tmp/restore-db.dump"
# shellcheck disable=SC2086
$COMPOSE exec -T postgres sh -c 'exec pg_restore --clean --if-exists --dbname="postgresql://careeros:$POSTGRES_PASSWORD@localhost:5432/careeros" /tmp/restore-db.dump'
# shellcheck disable=SC2086
$COMPOSE exec -T postgres sh -c 'rm -f /tmp/restore-db.dump'

# 2. Files: stream the tarball straight into tar inside web (no staging
# file — web runs with a read-only rootfs, so `docker cp` cannot land
# files there; stdin streaming avoids that entirely).
# shellcheck disable=SC2086
$COMPOSE exec -T web tar -xzf - -C /app/data < "$IN/files.tgz"

# 3. Migrations to head + report current revision.
# shellcheck disable=SC2086
$COMPOSE exec -T web alembic upgrade head
# shellcheck disable=SC2086
$COMPOSE exec -T web alembic current

echo "Restore from $IN complete"
