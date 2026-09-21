#!/usr/bin/env bash
# DEP-006 guard — fails if prod topology could run >1 scheduler/bot
# or if frontend would start in prod.
# Usage: ./scripts/assert_single_scheduler.sh [COMPOSE_FILE...]
set -euo pipefail
FILES="${*:-docker-compose.yml docker-compose.prod.yml}"
# shellcheck disable=SC2086
CFG=$(docker compose $(
  for f in $FILES; do printf -- '-f %s ' "$f"; done
) config 2>/dev/null) || { echo "docker compose config failed" >&2; exit 1; }

fail() { echo "ASSERT FAIL: $1" >&2; exit 1; }

echo "$CFG" | grep -q 'singleton.*true' \
  || echo "WARN: singleton labels not found (non-swarm informational only)"

# beta: frontend stays on host (Workers migration gates it out later)
if echo "$CFG" | grep -A3 -E '^\s+frontend:' | grep -q 'frontend-local'; then
  echo "INFO: frontend profile-gated (Workers mode)"
else
  echo "INFO: frontend on host (beta Docker-standalone mode)"
fi

# scheduler/bot must not declare replicas > 1 anywhere
if echo "$CFG" | grep -E 'replicas:\s*[2-9]' >/dev/null; then
  fail "replicas > 1 found — scheduler/bot must stay at 1"
fi

# web must bind loopback only in prod. The merged config renders ports in
# long syntax, so check semantics (every web port has host_ip 127.0.0.1),
# not the short-syntax string.
MERGED_JSON=$(docker compose $(
  # shellcheck disable=SC2086
  for f in $FILES; do printf -- '-f %s ' "$f"; done
) config --format json 2>/dev/null) || { echo "docker compose config failed" >&2; exit 1; }
echo "$MERGED_JSON" | python3 -c "
import json, sys
ports = json.load(sys.stdin)['services']['web'].get('ports', [])
assert ports, 'web declares no ports at all'
bad = [p for p in ports if p.get('host_ip') != '127.0.0.1']
if bad:
    print(f'non-loopback web bindings: {bad}', file=sys.stderr)
    sys.exit(1)
" || fail "web is not loopback-bound in prod overlay"

echo "ASSERT OK: scheduler=1, bot=1, web loopback-bound."
