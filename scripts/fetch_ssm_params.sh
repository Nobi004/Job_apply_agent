#!/usr/bin/env bash
# DEP-010 — fetch SSM Parameter Store (/careeros/<env>/*) to a 0600 env file.
# Secrets never print. --dry-run lists parameter NAMES only (no values).
#
# Usage (on the AWS host; instance role needs docs/deployment/ssm-iam-policy.json):
#   sudo ./scripts/fetch_ssm_params.sh [--env prod] [--out /etc/careeros/.env.prod]
#   ./scripts/fetch_ssm_params.sh --env staging --dry-run
set -euo pipefail

ENV_NAME="prod"
OUT="/etc/careeros/.env.prod"
DRY_RUN="0"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --env) ENV_NAME="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    --dry-run) DRY_RUN="1"; shift ;;
    *) echo "unknown arg: $1" >&2; exit 1 ;;
  esac
done

case "$ENV_NAME" in
  prod|staging) ;;
  *) echo "error: --env must be prod or staging" >&2; exit 1 ;;
esac

PREFIX="/careeros/$ENV_NAME"
AWS_REGION="${AWS_REGION:-${AWS_DEFAULT_REGION:-}}"
if [[ -z "$AWS_REGION" ]]; then
  AWS_REGION=$(curl -fsS --max-time 3 http://169.254.169.254/latest/meta-data/placement/region 2>/dev/null || true)
fi
REGION_ARGS=()
if [[ -n "$AWS_REGION" ]]; then REGION_ARGS=(--region "$AWS_REGION"); fi

if [[ "$DRY_RUN" == "1" ]]; then
  echo "# parameters under $PREFIX (names only):"
  aws "${REGION_ARGS[@]}" ssm get-parameters-by-path \
    --path "$PREFIX" --recursive \
    --query 'Parameters[].Name' --output text | tr '\t' '\n' | sort
  exit 0
fi

TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
: > "$TMP"

NEXT=""
while :; do
  if [[ -z "$NEXT" ]]; then
    PAGE=$(aws "${REGION_ARGS[@]}" ssm get-parameters-by-path \
      --path "$PREFIX" --recursive --with-decryption \
      --query '{Token: NextToken, Pairs: Parameters[].[Name, Value]}' \
      --output json)
  else
    PAGE=$(aws "${REGION_ARGS[@]}" ssm get-parameters-by-path \
      --path "$PREFIX" --recursive --with-decryption \
      --starting-token "$NEXT" \
      --query '{Token: NextToken, Pairs: Parameters[].[Name, Value]}' \
      --output json)
  fi
  # Render KEY='value' lines with strict name allowlisting (values never echoed).
  printf '%s' "$PAGE" | CAREEROS_PREFIX="$PREFIX" OUT_TMP="$TMP" python3 -c "
import json, os, sys
page = json.load(sys.stdin)
prefix = os.environ['CAREEROS_PREFIX'] + '/'
safe = set('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_')
lines = []
for name, value in page.get('Pairs') or []:
    if not name.startswith(prefix):
        raise SystemExit(f'refusing out-of-prefix parameter: {name}')
    key = name[len(prefix):]
    if not key or '/' in key or not set(key) <= safe:
        raise SystemExit(f'refusing unsafe parameter name: {name}')
    lines.append(key + '=' + chr(39) + value.replace(chr(39), chr(39)+chr(92)+chr(39)+chr(39)) + chr(39))
with open(os.environ['OUT_TMP'], 'a') as f:
    f.write(chr(10).join(lines) + (chr(10) if lines else ''))
"
  NEXT=$(printf '%s' "$PAGE" | python3 -c "import json,sys; print(json.load(sys.stdin).get('Token') or '')")
  [[ -z "$NEXT" ]] && break
done

OWNER="${SUDO_USER:-root}"
install -m 0600 -o "$OWNER" -g "$OWNER" "$TMP" "$OUT"
COUNT=$(grep -c '=' "$OUT" || true)
echo "wrote $OUT ($COUNT vars, mode 0600). Restart services to apply."
