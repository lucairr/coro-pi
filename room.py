"""One room, one player, atomic on-disk snapshots. No secrets persisted."""
import json
import secrets
import time
from collections import Counter
from pathlib import Path

from pikabase import normalize_name, position


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def check(ok, message="Richiesta non valida", code=400):
    if not ok:
        raise Problem(message, code)


def token():
    return secrets.token_urlsafe(24)


class Room:
    def __init__(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = folder / "serata.json"
        state = json.loads(self.path.read_text()) if self.path.is_file() else {}
        self.queue = state.get("queue", [])
        self.current = state.get("current")
        self.history = state.get("history", [])
        self.volume = state.get("volume", 80)
        self.festive = state.get("festive", False)
        self.playing = False
        self.locked = False
        self.restart = 0
        self.error = ""
        self.progress = [0, 0]
        self.tv_seen = -100
        self.guests = {}
        self.code = f"{secrets.randbelow(1000000):06}"
        self.host = f"{secrets.randbelow(100000000):08}"
        self.applause = set()

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(queue=self.queue, current=self.current,
                                       history=self.history, volume=self.volume, festive=self.festive)))
        tmp.replace(self.path)

    def refresh_labels(self, catalog):
        """Refresh local labels in saved turns without changing playback or order."""
        changed = False
        for item in [self.current, *self.queue, *self.history]:
            if not item:
                continue
            song = item["song"]
            entry = catalog.get(song["id"])
            if not entry:
                continue
            metadata = entry[0]
            if (song["title"], song["artist"]) != (metadata["title"], metadata["artist"]):
                song.update(title=metadata["title"], artist=metadata["artist"])
                changed = True
        if changed:
            self.save()

    def join(self, name):
        name = normalize_name(name)
        check(1 <= len(name) <= 24, "Nome da 1 a 24 caratteri")
        check(len(self.guests) < 200, "Sala piena")
        session = token()
        self.guests[session] = dict(name=name, host=False, avatar=secrets.randbelow(9), owner=token(), active=time.monotonic())
        return session

    def snapshot(self, guest=None):
        def public(item):
            if item is None:
                return None
            return dict({k: v for k, v in item.items() if k != "owner"},
                        mine=bool(guest and item["owner"] == guest["owner"]))
        now = time.monotonic()
        return dict(queue=[public(i) for i in self.queue], current=public(self.current),
                    history=[public(i) for i in self.history[-15:][::-1]],
                    playing=self.playing, volume=self.volume, restart=self.restart,
                    locked=self.locked, applause=len(self.applause), error=self.error,
                    clapped=bool(guest and guest["owner"] in self.applause),
                    avatar=guest["avatar"] if guest else 0, name=guest["name"] if guest else "", host=bool(guest and guest["host"]),
                    online=sum(now - g["active"] < 15 for g in self.guests.values()),
                    tv=now-self.tv_seen < 6, progress=self.progress)

    def add(self, guest, song, partner):
        check(not self.locked or guest["host"], "Prenotazioni chiuse", 403)
        check(len(self.queue) < 60, "Scaletta piena")
        names = [guest["name"]]
        other = normalize_name(partner)
        if other:
            check(len(other) <= 24 and other.casefold() != names[0].casefold(),
                  "Inserisci un secondo nome diverso, massimo 24 caratteri")
            names.append(other)
        active = self.queue + ([self.current] if self.current else [])
        check(not any(i["song"]["id"] == song["id"] for i in active), "Brano già in scaletta", 409)
        check(sum(i["owner"] == guest["owner"] for i in active) < 3, "Massimo 3 brani per telefono")
        for name in names:
            check(sum(name.casefold() in map(str.casefold, i["names"]) for i in active) < 3,
                  "Massimo 3 brani per cantante")
        turns = Counter(n.casefold() for i in self.history if i["complete"] for n in i["names"])
        if self.current:
            turns.update(n.casefold() for n in self.current["names"])
        index = position(self.queue, turns, names)
        self.queue.insert(index, dict(song=song, names=names, avatar=guest["avatar"], owner=guest["owner"], id=token()))
        self.save()

    def advance(self, completed):
        if self.current:
            self.history.append(dict(self.current, complete=completed, applause=len(self.applause)))
            self.history = self.history[-100:]
        self.current = self.queue.pop(0) if self.queue else None
        self.playing = bool(self.current)
        self.progress = [0, 0]
        self.error = ""
        self.applause.clear()

    def action(self, guest, act, body):
        ident = body.get("id")
        if act in ("clap", "restart", "pause", "skip", "play"):
            check(ident == (self.current or {}).get("id"), "Brano cambiato", 409)
        if act == "avatar":
            value = body.get("value")
            check(self.festive and type(value) is int and 0 <= value < 9)
            guest["avatar"] = value
            for item in self.queue + ([self.current] if self.current else []):
                if item["owner"] == guest["owner"]:
                    item["avatar"] = value
            self.save()
            return
        if act == "clap":
            check(self.current, "Nessuno sul palco")
            self.applause.add(guest["owner"])
            return
        if act == "remove":
            item = next((i for i in self.queue if i["id"] == ident), None)
            check(item, "Brano già rimosso", 409)
            check(guest["host"] or item["owner"] == guest["owner"], "Solo il gestore", 403)
            self.queue.remove(item)
        else:
            check(guest["host"], "Solo il gestore", 403)
            if act == "play":
                check(self.current or self.queue, "Scaletta vuota")
                if not self.current:
                    self.advance(False)
                elif self.error:
                    self.restart += 1
                self.playing = True
                self.error = ""
            elif act == "pause":
                self.playing = False
            elif act == "skip":
                check(self.current, "Nessun brano")
                self.advance(False)
            elif act == "restart":
                check(self.current, "Nessun brano")
                self.restart += 1
                self.error = ""
                self.playing = True
            elif act == "volume":
                v = body.get("value")
                check(type(v) is int and 0 <= v <= 100)
                self.volume = v
            elif act == "lock":
                check(type(body.get("value")) is bool)
                self.locked = body["value"]
            elif act == "reset":
                self.current = None
                self.queue.clear()
                self.history.clear()
                self.advance(False)
                self.locked = False
                self.guests = {k:v for k,v in self.guests.items() if v is guest}
                self.code = f"{secrets.randbelow(1000000):06}"
            else:
                raise Problem("Comando sconosciuto")
        self.save()

    def heartbeat(self, data):
        self.tv_seen = time.monotonic()
        if not self.current or data.get("id") != self.current["id"] or data.get("restart") != self.restart:
            return
        for key in ("elapsed", "duration"):
            check(type(data.get(key)) is int and 0 <= data[key] < 10000000)
        self.progress = [data["elapsed"], data["duration"]]
        if self.playing and data.get("ended") is True:
            self.advance(True)
            self.save()
        elif self.playing and data.get("failed") is True:
            self.playing = False
            self.error = "Riproduzione non riuscita. Riprova o salta il brano."
