"""Local read-only index, LRC parser and optional YouTube metadata search."""
import asyncio
import hashlib
import json
import re
from pathlib import Path

from pikabase import YOUTUBE_ID_PATTERN

EXTENSIONS = {".mp4", ".webm", ".mp3", ".ogg", ".wav", ".m4a", ".flac"}
STAMP = re.compile(r"\[(\d{1,3}):([0-5]\d)(?:[.:](\d{1,3}))?\]")


def lyrics(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 256000:
        return []
    lines = []
    offset = 0
    for line in path.read_text("utf-8-sig", errors="replace").splitlines():
        change = re.search(r"\[offset:([+-]?\d{1,6})\]", line, re.I)
        if change:
            offset = int(change[1]) / 1000
        text = STAMP.sub("", line).strip()[:220]
        for minute, second, digits in STAMP.findall(line):
            seconds = int(minute)*60 + int(second) + float("0." + digits)
            lines.append((seconds, text))
    return sorted((max(0, t-offset), s) for t, s in lines)[:2500]


def scan(root: Path):
    result = {}
    for path in sorted(root.rglob("*")):
        ext = path.suffix.lower()
        if ext not in EXTENSIONS or path.is_symlink() or not path.is_file():
            continue
        if not path.resolve().is_relative_to(root.resolve()):
            continue
        key = hashlib.sha256(str(path.relative_to(root)).encode()).hexdigest()[:20]
        name = re.sub(r"(?:---| \[)[\w-]{11}\]?$", "", path.stem)
        artist, _, title = name.rpartition(" - ")
        lrc = path.with_suffix(".lrc")
        result[key] = (dict(id=key, title=title or name, artist=artist or "Base locale",
                            kind="Video" if ext in {".mp4", ".webm"} else
                            "LRC" if lrc.is_file() and not lrc.is_symlink() else "Audio"), path)
    return result


async def search_youtube(binary, query):
    proc = await asyncio.create_subprocess_exec(
        binary, "--ignore-config", "--flat-playlist", "--no-warnings", "--dump-json",
        "--socket-timeout", "6", "--retries", "1", "--", "ytsearch8:" + query + " karaoke",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=20)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    if proc.returncode != 0:
        raise OSError("YouTube")
    hits = []
    for line in out.splitlines():
        row = json.loads(line)
        if YOUTUBE_ID_PATTERN.fullmatch(row.get("id") or ""):
            hits.append(dict(id="yt-"+row["id"], title=str(row.get("title") or "Video")[:140],
                             artist=str(row.get("channel") or "YouTube")[:80], kind="YouTube"))
    return hits
