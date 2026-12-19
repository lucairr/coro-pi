"""Adapted from PiKaraoke 1.23.0 by Vic Wong and contributors, GPL-3.0.
See NOTICE.md. Changes: standalone queue, no placeholder singers, shared duet credit.
"""
import re
import unicodedata
from urllib.parse import parse_qs, urlparse


def normalize_name(raw: str) -> str:
    """Canonical form of a singer name: the one shape stored and compared.

    NFC (not NFKC, which would rewrite full-width and compatibility CJK), drop
    control and format characters, collapse internal whitespace, trim. Idempotent.
    An empty result is a blank name; callers also reject over SINGER_NAME_MAX_LENGTH.
    """
    text = unicodedata.normalize("NFC", raw)
    # Drop non-whitespace control/format chars (a tab is Cc, but split() below
    # must still see it as a separator, so whitespace is kept through this).
    text = "".join(c for c in text if c.isspace() or unicodedata.category(c) not in ("Cc", "Cf"))
    return " ".join(text.split())


YOUTUBE_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{11}")


def get_youtube_id_from_url(url: str) -> str | None:
    """Extract the YouTube video ID from a URL.

    Supports youtube.com/watch?v=, m.youtube.com/?v=, youtube.com/v/,
    youtube.com/shorts/, and youtu.be/ formats.

    The ID is validated against the canonical 11-character shape so tracking
    params (&pp=, &t=, &si=) can never leak into the ID and silently break
    lookups of the downloaded file.

    Args:
        url: YouTube video URL.

    Returns:
        The video ID string, or None if parsing failed.
    """
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    video_id = ""
    if host == "youtu.be" or host.endswith(".youtu.be"):
        video_id = parsed.path.lstrip("/").split("/")[0]
    elif host in ("youtube.com", "youtube-nocookie.com") or host.endswith(
        (".youtube.com", ".youtube-nocookie.com")
    ):
        video_id = parse_qs(parsed.query).get("v", [""])[0]
        if not video_id:
            parts = [p for p in parsed.path.split("/") if p]
            if len(parts) >= 2 and parts[0] in ("v", "shorts", "embed", "live"):
                video_id = parts[1]

    if not YOUTUBE_ID_PATTERN.fullmatch(video_id):
        return None
    return video_id


def position(queue, history, performers):
    """Rank the duo by the partner who has already sung the most."""
    turns_taken = dict(history)
    current_round = max(max(turns_taken.values(), default=0) - 1, 0)
    # Ranked on the round first, then on turns sung, so that within one round
    # the singer who has had least goes first. Taking a turn settles the debt
    # whatever it was, which is what holds catching up to a single song.
    ranks = {
        singer: (max(turns, current_round), turns) for singer, turns in turns_taken.items()
    }

    def rank(names):
        return max(ranks.get(n.casefold(), (current_round, 0)) for n in names)

    placed = []
    for item in queue:
        turn = rank(item["names"])
        placed.append(turn)
        for name in item["names"]:
            ranks[name.casefold()] = (turn[0] + 1, turn[0] + 1)
    target = rank(performers)
    for index, other in enumerate(placed):
        if other > target:
            return index
    return len(queue)
