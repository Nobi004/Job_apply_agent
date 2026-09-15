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
#
# File restore semantics: WIPE-FIRST, not additive. Before the tarball is
# streamed in, every existing entry under /app/data is deleted, so stale
# files that are absent from the backup cannot survive the restore. This
# wipe is gated: the script aborts unless RESTORE_WIPE_CONFIRM=yes is
# exported (explicit operator acknowledgement). See
# docs/release/BACKUP_RESTORE.md §8.
set -euo pipefail

IN="${1:?usage: scripts/restore.sh <backup-dir>}"
test -f "$IN/db.dump" || { echo "missing: $IN/db.dump" >&2; exit 1; }
test -f "$IN/files.tgz" || { echo "missing: $IN/files.tgz" >&2; exit 1; }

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

# Wipe gate (I1): file restore deletes current /app/data contents first.
if [ "${RESTORE_WIPE_CONFIRM:-}" != "yes" ]; then
  echo "error: restore wipes the target database and ALL files under /app/data;" >&2
  echo "error: export RESTORE_WIPE_CONFIRM=yes to confirm, and stop writer" >&2
  echo "error: services (web/bot/scheduler) before restoring production." >&2
  exit 1
fi

PGCID="$(compose ps -q postgres)"
WEBCID="$(compose ps -q web)"
[ -n "$PGCID" ] || { echo "postgres container is not running" >&2; exit 1; }
[ -n "$WEBCID" ] || { echo "web container is not running" >&2; exit 1; }

# 1. Database: stage the dump inside postgres, restore, clean up.
docker cp "$IN/db.dump" "$PGCID:/tmp/restore-db.dump"
compose exec -T postgres sh -c 'exec pg_restore --clean --if-exists --dbname="postgresql://careeros:$POSTGRES_PASSWORD@localhost:5432/careeros" /tmp/restore-db.dump'
compose exec -T postgres sh -c 'rm -f /tmp/restore-db.dump'

# 2. Files: wipe /app/data contents first (POSIX sh glob loop — needs only
# rm, no findutils; covers dotfiles while never touching . / .. or the
# mountpoint itself), then stream the tarball straight into tar inside web
# (no staging file — web runs with a read-only rootfs, so `docker cp`
# cannot land files there; stdin streaming avoids that entirely).
compose exec -T web sh -c 'for f in /app/data/* /app/data/.[!.]* /app/data/..?*; do [ -e "$f" ] || [ -L "$f" ] || continue; rm -rf "$f"; done'
compose exec -T web tar -xzf - -C /app/data < "$IN/files.tgz"

# 3. Migrations to head + report current revision.
compose exec -T web alembic upgrade head
compose exec -T web alembic current

echo "Restore from $IN complete"
