#!/usr/bin/env bash
# Raspberry Pi OS Desktop, 64 bit. Run from a clone or an extracted archive.
set -euo pipefail
cd "$(dirname "$0")"
[[ $EUID -ne 0 ]] || { echo "Avvia con bash install.sh, senza sudo."; exit 1; }
yt=0
demo=1
kiosk=0
for opt in "$@"; do
    case "$opt" in
      --youtube) yt=1 ;;
      --no-demo) demo=0 ;;
      --kiosk) kiosk=1 ;;
      *) echo "Uso: bash install.sh [--youtube] [--no-demo] [--kiosk]"; exit 2 ;;
    esac
done
packages=(python3 python3-aiohttp chromium curl)
if ((yt)); then packages+=(yt-dlp); fi
sudo apt-get update
sudo apt-get install -y "${packages[@]}"
/usr/bin/python3 -m unittest discover -s tests -q
umask 077
app="$HOME/.local/opt/coro-pi"
data="$HOME/.local/share/coro-pi"
config="$HOME/.config/coro-pi"
units="$HOME/.config/systemd/user"
mkdir -p "$app/web" "$units" "$config" "$data" "$HOME/pikaraoke-songs"
install -m 600 server.py room.py party.py media.py qrcodegen.py pikabase.py LICENSE NOTICE.md "$app/"
install -m 600 web/*.html web/*.js web/*.css web/icon.svg web/stage.webp "$app/web/"
install -m 700 run.sh kiosk.sh "$app/"
if ((yt)); then touch "$config/youtube"; else rm -f "$config/youtube"; fi
if ((demo)); then
    echo "Creo le tre basi di prova…"
    /usr/bin/python3 demo.py "$HOME/pikaraoke-songs/Coro demo"
fi
cat > "$units/coro-pi.service" <<'UNIT'
[Unit]
Description=Coro karaoke
[Service]
Type=simple
ExecStart=%h/.local/opt/coro-pi/run.sh
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
UMask=0077
[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload
systemctl --user enable coro-pi.service
systemctl --user restart coro-pi.service
if ((kiosk)); then
    mkdir -p "$HOME/.config/labwc"
    auto="$HOME/.config/labwc/autostart"
    if [[ ! -e "$auto" && -f /etc/xdg/labwc/autostart ]]; then
        cp /etc/xdg/labwc/autostart "$auto"
    fi
    entry='"$HOME/.local/opt/coro-pi/kiosk.sh" & # coro-pi'
    if ! grep -Fqx "$entry" "$auto" 2>/dev/null; then
        printf '\n%s\n' "$entry" >> "$auto"
    fi
fi
for attempt in {1..50}; do
    if curl --noproxy '*' -fsS http://127.0.0.1:8787/tv >/dev/null 2>&1 && systemctl --user is-active --quiet coro-pi; then
        echo 'Coro pronto. Verifica il codice gestore con cat ~/.local/share/coro-pi/gestore.txt'
        echo 'Palco sul Pi: http://127.0.0.1:8787/tv'
        if ((kiosk)) && [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
            nohup "$app/kiosk.sh" >"$data/kiosk.log" 2>&1 </dev/null &
        fi
        exit 0
    fi
    sleep 1
done
echo "Avvio non riuscito. Consulta journalctl --user -u coro-pi -n 40" >&2
exit 1
