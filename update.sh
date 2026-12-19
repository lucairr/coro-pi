#!/usr/bin/env bash
# Upgrade only an existing Coro installation. No APT, browser launch or music changes.
set -euo pipefail
cd "$(dirname "$0")"
app="$HOME/.local/opt/coro-pi"
unit="$HOME/.config/systemd/user/coro-pi.service"
[[ $EUID -ne 0 && -x "$app/run.sh" && -f "$unit" ]] || {
    echo 'Esegui come utente della prima installazione. Per installare da zero usa bash install.sh --kiosk --youtube.'
    exit 1
}
umask 077
/usr/bin/python3 -m unittest discover -s tests -q
tmp=$(mktemp -d "$HOME/.local/opt/.coro-stage.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/web"
install -m 600 server.py room.py party.py media.py qrcodegen.py pikabase.py LICENSE NOTICE.md "$tmp/"
install -m 600 web/*.html web/*.js web/*.css web/icon.svg web/stage.webp "$tmp/web/"
install -m 700 run.sh kiosk.sh "$tmp/"
backup=$(mktemp -d "$HOME/.local/opt/.coro-backup.XXXXXXXX")
systemctl --user stop coro-pi
if ! mv "$app" "$backup/app"; then
    systemctl --user start coro-pi
    exit 1
fi
if mv "$tmp" "$app" && systemctl --user start coro-pi; then
    for attempt in {1..50}; do
        if systemctl --user is-active --quiet coro-pi && curl --noproxy '*' -fsS http://127.0.0.1:8787/api/appearance >/dev/null 2>&1; then
            echo "Coro 0.2.1 pronto. Aggiorna la TV con Ctrl+R e rientra dal telefono."
            echo 'PIN della regia: cat ~/.local/share/coro-pi/gestore.txt'
            echo "Versione precedente in $backup/app"
            exit 0
        fi
        sleep 1
    done
fi
echo 'Aggiornamento non riuscito. Ripristino del codice precedente.' >&2
systemctl --user stop coro-pi || true
if [[ -d "$app" ]]; then mv "$app" "$backup/failed"; fi
mv "$backup/app" "$app"
systemctl --user start coro-pi
exit 1
