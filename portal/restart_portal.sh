#!/bin/sh
# Restart the sandbox portal without root: the portal asks systemd to respawn itself.
set -eu

ENV_FILE=/home/claudeg/portal/portal.env
if [ -f "$ENV_FILE" ]; then
  # shellcheck disable=SC1090
  . "$ENV_FILE"
fi

: "${PORTAL_USER:=admin}"
: "${PORTAL_PASS:=gpu2026}"

response=$(curl --silent --show-error --fail \
  --user "$PORTAL_USER:$PORTAL_PASS" \
  --header 'Content-Type: application/json' \
  --request POST \
  http://127.0.0.1:8899/api/admin/system/restart)
printf '%s\n' "$response"
