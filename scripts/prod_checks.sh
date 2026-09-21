#!/usr/bin/env bash
# Pre-deploy readiness gate (run on the host before every production deploy).
# Fails fast on: low disk, unhealthy compose services, Alembic head drift,
# unreachable /health or /ready, scheduler scaled != 1.
# Usage: ./scripts/prod_checks.sh [--app-dir /opt/careeros] [--min-disk-pct 20]
set -euo pipefail

APP_DIR="/opt/careeros"
MIN_FREE_PCT=20
while [[ $# -gt 0 ]]; do
  case "$1" in
    --app-dir) APP_DIR="$2"; shift 2 ;;
    --min-disk-pct) MIN_FREE_PCT="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 1 ;;
  esac
done

cd "$APP_DIR"
COMPOSE=(docker compose -f docker-compose.yml -f docker-compose.prod.yml)
fail() { echo "CHECK FAIL: $1" >&2; exit 1; }

echo "[1/5] disk space..."
USED_PCT=$(df / --output=pcent | tail -1 | tr -dc '0-9')
FREE_PCT=$((100 - USED_PCT))
[[ "$FREE_PCT" -ge "$MIN_FREE_PCT" ]] || fail "only ${FREE_PCT}% free on / (need ${MIN_FREE_PCT}%)"

echo "[2/5] compose services..."
"${COMPOSE[@]}" ps --format json | python3 -c "
import json, sys
ok = True
for line in sys.stdin:
    line = line.strip()
    if not line: continue
    s = json.loads(line)
    state, name = s.get('State'), s.get('Name')
    print(f'  {name}: {state}')
    if state not in ('running', 'healthy'):
        ok = False
sys.exit(0 if ok else 1)
" || fail "services not all running/healthy"

echo "[3/5] scheduler singleton..."
N=$("${COMPOSE[@]}" ps scheduler --format json | grep -c '"State":"running"' || true)
[[ "$N" == "1" ]] || fail "scheduler running count = $N (must be 1)"

echo "[4/5] alembic head..."
CUR=$("${COMPOSE[@]}" run --rm web alembic current 2>/dev/null | awk '{print $1}')
HEAD=$("${COMPOSE[@]}" run --rm web alembic heads 2>/dev/null | awk '{print $1}')
[[ -n "$CUR" && "$CUR" == "$HEAD" ]] || fail "migration drift CUR=$CUR HEAD=$HEAD"

echo "[5/5] http probes..."
curl -sf http://127.0.0.1:8000/livez >/dev/null || fail "/livez unreachable"
curl -sf http://127.0.0.1:8000/ready >/dev/null || fail "/ready unreachable"

echo "ALL CHECKS PASSED"
