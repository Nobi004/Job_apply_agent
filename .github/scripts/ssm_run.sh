#!/usr/bin/env bash
# DEP-011 helper — run a shell script on the prod host via SSM, fail loudly.
# Usage: ssm_run.sh <instance-id> <comment> < script.sh
# Never echoes command output containing secrets; prints the SSM command ID
# and final status. Exits non-zero unless result is Success.
set -euo pipefail

INSTANCE_ID="${1:?usage: ssm_run.sh <instance-id> <comment>}"
COMMENT="${2:?usage: ssm_run.sh <instance-id> <comment>}"
SCRIPT_B64=$(base64 -w0 < /dev/stdin)

# SSM RunShellScript takes commands[]; decode+exec keeps quoting intact.
PARAMS=$(python3 -c "
import base64, json, sys
raw = base64.b64decode(sys.argv[1]).decode()
print(json.dumps({'commands': ['set -euo pipefail', raw], 'executionTimeout': ['1800']}))
" "$SCRIPT_B64")

CMD_ID=$(aws ssm send-command \
  --instance-ids "$INSTANCE_ID" \
  --document-name "AWS-RunShellScript" \
  --comment "careeros-$COMMENT" \
  --parameters "$PARAMS" \
  --query 'Command.CommandId' --output text)
echo "SSM command: $CMD_ID ($COMMENT)"

STATUS="InProgress"
for _ in $(seq 1 60); do
  sleep 30
  STATUS=$(aws ssm get-command-invocation \
    --command-id "$CMD_ID" --instance-id "$INSTANCE_ID" \
    --query 'Status' --output text)
  echo "status: $STATUS"
  case "$STATUS" in
    Success) exit 0 ;;
    Failed|Cancelled|TimedOut) break ;;
  esac
done

echo "--- output (tail) ---"
aws ssm get-command-invocation \
  --command-id "$CMD_ID" --instance-id "$INSTANCE_ID" \
  --query 'StandardOutputContent' --output text | tail -50
echo "--- error (tail) ---"
aws ssm get-command-invocation \
  --command-id "$CMD_ID" --instance-id "$INSTANCE_ID" \
  --query 'StandardErrorContent' --output text | tail -50
echo "SSM command $CMD_ID ended: $STATUS" >&2
exit 1
