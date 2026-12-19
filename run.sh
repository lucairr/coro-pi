#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
args=()
if [[ -f "$HOME/.config/coro-pi/youtube" ]]; then args+=(--youtube); fi
if [[ -s "$HOME/.config/coro-pi/ip" ]]; then
    ip=$(cat "$HOME/.config/coro-pi/ip")
else
    ip=127.0.0.1
    for attempt in {1..20}; do
        ip=$(/usr/bin/python3 -c 'from server import ip_lan; print(ip_lan())')
        if [[ "$ip" != 127.0.0.1 ]]; then break; fi
        sleep 1
    done
fi
exec /usr/bin/python3 server.py --ip "$ip" "${args[@]}"
