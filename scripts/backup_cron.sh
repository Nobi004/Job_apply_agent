#!/usr/bin/env bash
# DEP-013 — nightly backup wrapper: backup.sh → R2 upload → retention prune.
# Runs from systemd timer (see docs/deployment/AWS.md appendix) or cron.
# Secrets never print. Retention: daily 7 / weekly 4 (Sundays kept as weekly).
#
# Usage: ./scripts/backup_cron.sh [--app-dir /opt/careeros] [--keep-daily 7] [--keep-weekly 4]
set -euo pipefail

APP_DIR="/opt/careeros"
KEEP_DAILY=7
KEEP_WEEKLY=4
while [[ $# -gt 0 ]]; do
  case "$1" in
    --app-dir) APP_DIR="$2"; shift 2 ;;
    --keep-daily) KEEP_DAILY="$2"; shift 2 ;;
    --keep-weekly) KEEP_WEEKLY="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 1 ;;
  esac
done

set -a; . /etc/careeros/.env.prod; set +a
cd "$APP_DIR"

STAMP="$(date +%F)"
OUT="./backups/$STAMP"
./scripts/backup.sh "$OUT"

# Upload to R2 backups bucket (endpoint/bucket from env, never logged).
: "${R2_BUCKET_NAME:?R2_BUCKET_NAME must be set}"
: "${R2_ENDPOINT:?R2_ENDPOINT must be set}"
aws s3 cp "$OUT/db.dump" "s3://$R2_BUCKET_NAME/nightly/$STAMP/db.dump" --endpoint-url "$R2_ENDPOINT"
aws s3 cp "$OUT/files.tgz" "s3://$R2_BUCKET_NAME/nightly/$STAMP/files.tgz" --endpoint-url "$R2_ENDPOINT"
aws s3 cp "$OUT/SHA256SUMS" "s3://$R2_BUCKET_NAME/nightly/$STAMP/SHA256SUMS" --endpoint-url "$R2_ENDPOINT"

# Retention prune (local copies; R2 lifecycle rule mirrors this — see R2.md).
# Weekly keep: Sundays. Otherwise keep newest KEEP_DAILY dailies.
cd ./backups
DOW="$(date +%u)"  # 7 = Sunday
if [[ "$DOW" == "7" ]]; then
  # Weekly snapshot: rename to weekly-<date> so daily pruning skips it.
  mv "$STAMP" "weekly-$STAMP"
fi
# Prune plain dailies beyond retention (oldest first).
# NOTE: pre-* pre-deploy backups are NOT pruned here — they are per-release
# evidence, cleaned manually after the release is declared stable.
ls -1d 20[0-9][0-9]-[0-9][0-9]-[0-9][0-9] 2>/dev/null | sort | head -n -"$KEEP_DAILY" | xargs -r rm -rf
# Prune weeklies beyond retention.
ls -1d weekly-* 2>/dev/null | sort | head -n -"$KEEP_WEEKLY" | xargs -r rm -rf

echo "nightly backup complete: $STAMP (dailies kept: $KEEP_DAILY, weeklies: $KEEP_WEEKLY)"
