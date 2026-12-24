#!/usr/bin/env bash
# Runtime check (app must be up): Compose config, listening socket, LAN access.
# Curling our own LAN address does not replace a test from a second device.
set -euo pipefail

port=8000
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
fail() { echo "FAIL: $*" >&2; exit 1; }

"$root/scripts/check-compose-bind.sh"

curl -fsS --max-time 5 -o /dev/null "http://127.0.0.1:$port/health" ||
  fail "app does not answer on 127.0.0.1:$port (run 'make up' first)"

# On Linux the proxy socket belongs to root, which lsof would not show.
if [[ $(uname -s) == Linux ]]; then
  listeners=$(ss -H -ltn "sport = :$port" | awk '{print $4}')
else
  listeners=$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -Fn | sed -n 's/^n//p')
fi
[[ -n $listeners ]] || fail "no listening socket found on port $port"
if grep -qv "^127\.0\.0\.1:$port\$" <<<"$listeners"; then
  fail "port $port listens beyond 127.0.0.1: $(tr '\n' ' ' <<<"$listeners")"
fi
echo "OK: listening on 127.0.0.1:$port only"

lan_ip=""
if [[ $(uname -s) == Linux ]]; then
  lan_ip=$(ip -4 route get 1.1.1.1 | sed -n 's/.* src \([0-9.]*\).*/\1/p')
else
  for iface in $(route -n get default 2>/dev/null | awk '/interface:/ {print $2}') en0 en1; do
    lan_ip=$(ipconfig getifaddr "$iface" 2>/dev/null) && break
  done
fi
[[ -n $lan_ip ]] || fail "no LAN IP found, cannot test LAN access"

if curl -s --noproxy '*' --max-time 5 -o /dev/null "http://$lan_ip:$port/health"; then
  fail "app is reachable on the LAN at $lan_ip:$port"
fi
echo "OK: not reachable at $lan_ip:$port"
