#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-$ROOT/.env.oracle}"
COMPOSE=(docker compose --env-file "$ENV_FILE" -f "$ROOT/docker-compose.oracle.yml")
DATA_DIR="${CAREEROS_DATA_DIR:-/opt/careeros/data}"
BACKUP_DIR="${CAREEROS_BACKUP_DIR:-/opt/careeros/backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
[[ -f "$ENV_FILE" ]] || { echo "Missing $ENV_FILE" >&2; exit 2; }
mkdir -p "$BACKUP_DIR" "$DATA_DIR"
"${COMPOSE[@]}" exec -T api python -c 'import sqlite3; s=sqlite3.connect("/home/careeros-demo/demo.db"); d=sqlite3.connect("/home/careeros-demo/.demo.db.backup"); s.backup(d); d.close(); s.close()'
ARCHIVE="$BACKUP_DIR/careeros-$STAMP.tar.gz"
tar -czf "$ARCHIVE" -C "$DATA_DIR" .demo.db.backup data
rm -f "$DATA_DIR/.demo.db.backup"
sha256sum "$ARCHIVE" > "$ARCHIVE.sha256"
find "$BACKUP_DIR" -maxdepth 1 -type f -name 'careeros-*.tar.gz' -mtime +7 -delete
echo "Created $ARCHIVE; copy archive and checksum off this VM."
