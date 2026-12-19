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


# Delimit only spaced dashes, so names such as AC-DC remain intact.
SEPARATOR = re.compile(r"\s+[-–—]\s+")
VIDEO_ID = re.compile(r"(?:---[A-Za-z0-9_-]{11}|\s+\[[A-Za-z0-9_-]{11}\])$")
TAG = re.compile(
    r"(?:\s+[-–—|]\s+|\s*[\[(]\s*)"
    r"(?:(?:base\s+|versione\s+)?karaoke\b|base\s+(?:musicale|strumentale)\b|"
    r"strumentale\b|instrumental\b|fair\s+use\b|backing\s+track\b|"
    r"senza\s+voce\b|con\s+testo\b)",
    re.I,
)


def song_labels(stem):
    """Parse local filenames only. A technical suffix is never the main title."""
    name = VIDEO_ID.sub("", stem.strip()).strip() or stem
    parts = SEPARATOR.split(name, maxsplit=1)
    if len(parts) == 1:
        artist, title = "Base locale", name
    else:
        artist, title = parts
    # Match the start of a trailing label, including nested tags such as
    # "(Karaoke - Strumentale) [base karaoke]" and " - Karaoke (Fair Use)".
    tag = TAG.search(title)
    if tag and title[:tag.start()].strip():
        title = title[:tag.start()].rstrip()
    return artist, title or name


def scan(root: Path):
    result = {}
    for path in sorted(root.rglob("*")):
        ext = path.suffix.lower()
        if ext not in EXTENSIONS or path.is_symlink() or not path.is_file():
            continue
        if not path.resolve().is_relative_to(root.resolve()):
            continue
        key = hashlib.sha256(str(path.relative_to(root)).encode()).hexdigest()[:20]
        artist, title = song_labels(path.stem)
        lrc = path.with_suffix(".lrc")
        result[key] = (dict(id=key, title=title, artist=artist,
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
