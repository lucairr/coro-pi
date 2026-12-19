#!/usr/bin/env python3
"""Coro • Raspberry Pi karaoke."""
import argparse
import asyncio
import ipaddress
import math
import os
import secrets
import shutil
import subprocess
import time
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path

from aiohttp import web
from party import Party, LIMIT
from media import scan, lyrics, search_youtube
from pikabase import get_youtube_id_from_url, YOUTUBE_ID_PATTERN
from qrcodegen import QrCode
from room import Room, Problem, check

WEB = Path(__file__).resolve().parent / "web"
LOCAL = {"localhost", "127.0.0.1"}
FILES = {"app.js", "tv.js", "style.css", "stage.webp", "icon.svg", "party.js", "party.css"}


def allowed_ip(ip):
    return any(ip in ipaddress.ip_network(net) for net in
               ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def ip_lan():
    try:
        addresses = subprocess.check_output(["hostname", "-I"], text=True).split()
        for addr in addresses:
            ip = ipaddress.ip_address(addr)
            if allowed_ip(ip):
                return addr
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return "127.0.0.1"


@lru_cache(maxsize=3)
def qr(url):
    q = QrCode.encode_text(url, QrCode.Ecc.MEDIUM)
    n = q.get_size()
    d = "".join(f"M{x} {y}h1v1h-1z" for y in range(n) for x in range(n) if q.get_module(x,y))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 -4 {n+8} {n+8}" '
            f'shape-rendering="crispEdges"><rect x="-4" y="-4" width="{n+8}" height="{n+8}" '
            f'fill="white"/><path fill="#000" d="{d}"/></svg>')


def make_app(room, root, ip, port, youtube=False):
    catalog = scan(root)
    room.refresh_labels(catalog)
    party = Party(room.path.parent)
    room.festive = room.festive and bool(party.images)

    def theme_info():
        return dict(festive=room.festive, installed=bool(party.images))
    binary = shutil.which("yt-dlp") if youtube else None
    address = f"http://{ip}:{port}"
    hosts = {f"{h}:{port}" for h in LOCAL | {ip}}
    limits = defaultdict(deque)
    search_lock = asyncio.Semaphore(2)
    rescan_lock = asyncio.Lock()

    def rate(req, group, count, window=60):
        now = time.monotonic()
        hits = limits[req.remote, group]
        while hits and hits[0] <= now-window:
            hits.popleft()
        check(len(hits) < count, f"Troppi tentativi. Attendi {math.ceil(hits[0]+window-now) if hits else 1} s", 429)
        hits.append(now)

    @web.middleware
    async def guard(req, handler):
        try:
            host = req.headers.get("Host", "")
            check(host in hosts, "Indirizzo non valido", 403)
            if req.path.startswith(("/tv", "/media/", "/api/tv")):
                check(req.remote == "127.0.0.1" and host.split(":")[0] in LOCAL, "Solo sul Pi", 403)
            if req.method == "POST":
                check(req.headers.get("Origin") == "http://" + host, "Origine non valida", 403)
                expected = "application/octet-stream" if req.path == "/api/theme-pack" else "application/json"
                check(req.content_type == expected, "Formato non valido", 415)
                check("Content-Encoding" not in req.headers, "Compressione non ammessa", 415)
                rate(req, "post", 160, 10)
            response = await handler(req)
        except Problem as e:
            response = web.json_response({"error": str(e)}, status=e.status)
        except (ValueError, UnicodeError, RecursionError):
            response = web.json_response({"error": "Dati non validi"}, status=400)
        except web.HTTPException as e:
            response = web.json_response({"error": "Richiesta non valida"}, status=e.status)
        yt = " https://www.youtube.com https://s.ytimg.com" if youtube and req.path == "/tv" else ""
        response.headers.update({
            "Content-Security-Policy": "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
            "object-src 'none'; form-action 'none'; script-src 'self'" + yt +
            "; frame-src 'self'" + yt + "; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "X-Content-Type-Options": "nosniff", "Cross-Origin-Resource-Policy": "same-origin",
            "Cache-Control": "private, max-age=3600" if req.path == "/stage.webp" else "no-store",
        })
        return response

    tv_template = (WEB / "tv.html").read_text(encoding="utf-8")

    async def file(req):
        name = req.match_info.get("file")
        if req.path == "/tv":
            # Make the invitation visible even before the first player heartbeat.
            page = (tv_template.replace("<!--QR-->", qr(address + "/#" + room.code))
                    .replace("<!--CODE-->", room.code[:3] + " " + room.code[3:])
                    .replace("<!--ADDRESS-->", f"{ip}:{port}"))
            return web.Response(text=page, content_type="text/html")
        if req.path == "/":
            name = "index.html"
        else:
            check(name in FILES, "File non trovato", 404)
        return web.FileResponse(WEB / name)

    async def media(req):
        entry = catalog.get(req.match_info["key"])
        check(entry, "Brano non trovato", 404)
        path = entry[1]
        check(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root.resolve()),
              "File non disponibile", 404)
        if req.path.endswith("/lyrics"):
            return web.json_response(await asyncio.to_thread(lyrics, path.with_suffix(".lrc")))
        return web.FileResponse(path)

    async def appearance(req):
        return web.json_response({"festive": room.festive})

    async def api(req):
        nonlocal catalog
        action = req.match_info["action"]
        guest = room.guests.get(req.headers.get("Authorization", "").removeprefix("Bearer "))
        if action in ("scene", "cast", "tv-scene", "tv-cast"):
            # /api/tv* paths are also constrained to loopback by guard().
            check(action.startswith("tv-") or guest, "Rientra nella sala", 401)
            check(room.festive, "Tema non attivo", 404)
            payload, mime = party.images[action.removeprefix("tv-")]
            return web.Response(body=payload, content_type=mime)
        if action == "theme-pack":
            check(guest and guest["host"], "Solo il gestore", 403)
            rate(req, "pack", 4)
            check(req.content_length and req.content_length <= LIMIT, "Pacchetto troppo grande o vuoto", 413)
            data = bytearray()
            async for chunk in req.content.iter_chunked(32768):
                check(len(data) + len(chunk) <= LIMIT, "Pacchetto troppo grande", 413)
                data.extend(chunk)
            check(guest in room.guests.values(), "Sessione scaduta", 401)
            party.install(bytes(data))
            room.festive = True
            room.save()
            return web.json_response(theme_info())
        body = await req.json()
        check(isinstance(body, dict))
        def field(key):
            value = body.get(key, "")
            check(isinstance(value, str))
            value.encode("utf-8")
            return value
        def pin(secret):
            rate(req, "pin", 8)
            check(secrets.compare_digest(secret.encode(), field("code").encode()), "Codice errato", 403)
        if action == "join":
            pin(room.code)
            return web.json_response(dict(token=room.join(field("name"))))
        if action == "tv":
            room.heartbeat(body)
            return web.json_response(dict(**room.snapshot(), **theme_info(), code=room.code, url=address,
                                          qr=qr(address + "/#" + room.code), youtube=youtube))
        check(guest, "Rientra nella sala", 401)
        guest["active"] = time.monotonic()
        if action == "leave":
            room.guests.pop(req.headers["Authorization"].removeprefix("Bearer "), None)
            return web.json_response({"ok": True})
        if action == "host":
            pin(room.host)
            guest["host"] = True
        elif action == "theme":
            check(guest["host"], "Solo il gestore", 403)
            check(type(body.get("value")) is bool)
            check(not body["value"] or party.images, "Importa prima lo ZIP di Natale")
            room.festive = body["value"]
            room.save()
        elif action == "forget-theme":
            check(guest["host"], "Solo il gestore", 403)
            party.forget()
            room.festive = False
            room.save()
        elif action == "catalog":
            return web.json_response([item[0] for item in catalog.values()])
        elif action == "search":
            check(youtube, "YouTube disattivato", 403)
            query = field("query").strip()
            check(2 <= len(query) <= 120, "Scrivi almeno due caratteri")
            rate(req, "search", 8)
            if query.startswith(("https://", "http://")):
                key = get_youtube_id_from_url(query)
                check(key, "Link YouTube non valido")
                return web.json_response([dict(id="yt-"+key, title="Video "+key, artist="YouTube", kind="YouTube")])
            check(binary, "Ricerca non installata. Incolla il link YouTube.")
            check(not search_lock.locked(), "Ricerca occupata, riprova fra poco", 429)
            async with search_lock:
                try:
                    return web.json_response(await search_youtube(binary, query))
                except (OSError, TimeoutError, ValueError):
                    raise Problem("Ricerca non disponibile. Prova con un link.", 502)
        elif action == "add":
            key = field("song")
            if youtube and key.startswith("yt-") and YOUTUBE_ID_PATTERN.fullmatch(key[3:]):
                rate(req, "yt", 6)
                song = dict(id=key, title=field("title")[:140] or "YouTube",
                            artist=field("artist")[:80] or "YouTube", kind="YouTube")
            else:
                check(key in catalog, "Brano non trovato", 404)
                song = catalog[key][0]
            room.add(guest, song, field("partner"))
        elif action == "scan":
            check(guest["host"], "Solo il gestore", 403)
            rate(req, "scan", 3)
            async with rescan_lock:
                catalog = await asyncio.to_thread(scan, root)
                room.refresh_labels(catalog)
        elif action != "state":
            room.action(guest, action, body)
        return web.json_response(dict(**room.snapshot(guest), **theme_info(), youtube=youtube, search=bool(binary)))

    app = web.Application(middlewares=[guard], client_max_size=4096)
    app.add_routes([web.get("/api/appearance", appearance), web.get("/", file), web.get("/tv", file), web.get("/{file}", file),
                    web.get("/media/{key}", media), web.get("/media/{key}/lyrics", media),
                    web.post("/api/{action}", api)])
    return app


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--ip", type=str)
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--music", type=Path, default=Path.home() / "pikaraoke-songs")
    parser.add_argument("--data", type=Path, default=Path.home() / ".local/share/coro-pi")
    parser.add_argument("--youtube", action="store_true")
    args = parser.parse_args()
    args.ip = args.ip or ip_lan()
    addr = ipaddress.IPv4Address(args.ip)
    if str(addr) != "127.0.0.1" and not allowed_ip(addr):
        parser.error("Seleziona un IPv4 privato")
    args.music.mkdir(parents=True, exist_ok=True)
    room = Room(args.data)
    (args.data / "gestore.txt").write_text(room.host + "\n")
    print(f"TV http://127.0.0.1:{args.port}/tv • Sala http://{args.ip}:{args.port}", flush=True)
    app = make_app(room, args.music, args.ip, args.port, args.youtube)
    web.run_app(app, host=sorted({"127.0.0.1", args.ip}), port=args.port, access_log=None)
