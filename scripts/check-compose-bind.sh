#!/usr/bin/env bash
# Static check: every port published by Compose is bound to 127.0.0.1.
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
config=$(docker compose --project-directory "$root" -f "$root/docker-compose.yml" config --format json)

if ! jq -e '
  ([.services[].ports // [] | .[]]) as $ports
  | ($ports | length) > 0
    and ($ports | all(.host_ip == "127.0.0.1"))
    and ([.services[] | .network_mode] | all(. != "host"))
' <<<"$config" >/dev/null; then
  echo "FAIL: a Compose port is not bound to 127.0.0.1 only" >&2
  jq '.services | map_values({ports, network_mode})' <<<"$config" >&2
  exit 1
fi
echo "OK: compose publishes on 127.0.0.1 only"
