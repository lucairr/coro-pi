#!/usr/bin/env bash
set -eu
url=http://127.0.0.1:8787/tv
for attempt in {1..60}; do
    if curl --noproxy '*' -fsS "$url" >/dev/null 2>&1; then
        exec chromium --no-first-run --no-default-browser-check --kiosk --noerrdialogs \
          --autoplay-policy=no-user-gesture-required --user-data-dir="$HOME/.local/share/coro-pi/kiosk" "$url"
    fi
    sleep 1
done
echo "Server non raggiungibile. Controlla systemctl --user status coro-pi" >&2
exit 1
