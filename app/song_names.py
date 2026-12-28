"""What the name of a recording says: the song, who it is by, and which version of it this is.

Only the name itself and the songs already in the library are read; nothing is looked up online.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import difflib
import re
from typing import Any
import unicodedata

_EXTENSION = re.compile(r"\.(?:mp3|wav|flac|aif|aiff|aifc|m4a|m4b|aac|caf|ogg|oga|opus|mka|mp2|wma|amr|3gp|3ga|mp4|m4v|mov|webm|mkv|avi)$", re.IGNORECASE)
_BRACKETS = re.compile(r"[\(\[\{]([^\)\]\}]*)[\)\]\}]")
_NOISE = re.compile(
    r"^(?:official(?: music| lyric)?(?: video| audio| visuali[sz]er)?|music video|lyric video|lyrics?|audio|video|"
    r"visuali[sz]er|hd|hq|4k|1080p|720p|explicit|clean|full song|with lyrics|mp3\.\w+|[\w.-]+\.(?:com|net|pm|org|io))$",
    re.IGNORECASE,
)
#: "03 - Song" and "03. Song", but not "99 Luftballons" or "1-800".
_TRACK_NUMBER = re.compile(r"^\d{1,3}(?:\s*[-–.)]\s*)+(?=[^\W\d_])")
_SEPARATORS = (" - ", " – ", " — ", " | ", ": ")
_FEATURING = re.compile(r"\s+(?:feat\.?|ft\.?|featuring)\s+.*$", re.IGNORECASE)
#: "Studio" alone says it only in brackets, for a song can be called "Studio".
_FROM_THE_STUDIO = r"(?:studio|album) (?:version|take|recording)"
# (pattern, kind) in priority order; the first match wins.
_KIND_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bradio edit\b", re.IGNORECASE), "radio_edit"),
    (re.compile(r"\b(?:remix|rmx|re-?mix|bootleg|edit\s+mix|club mix|extended mix)\b", re.IGNORECASE), "remix"),
    (re.compile(r"\b(?:acoustic|unplugged|stripped)\b", re.IGNORECASE), "acoustic"),
    (re.compile(r"\b(?:in concert|concert|tour)\b", re.IGNORECASE), "concert"),
    (re.compile(r"\blive\b", re.IGNORECASE), "live"),
    (re.compile(r"\b(?:cover|covered by|tribute)\b", re.IGNORECASE), "cover"),
    (re.compile(rf"^studio$|\b{_FROM_THE_STUDIO}\b", re.IGNORECASE), "studio"),
)
_LAST_WORDS = re.compile(r"\b(?:live|acoustic|unplugged|remix|cover|radio edit|" + _FROM_THE_STUDIO + r")\b.*$", re.IGNORECASE)
_MATCH_RATIO = 0.84
_VERSION_TAIL = re.compile(r"(?:live|acoustic|unplugged|stripped|remix|cover|radio edit|in concert|" + _FROM_THE_STUDIO + r")\b", re.IGNORECASE)


def _plain(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).replace("_", " ").split())


def song_key(title: str) -> str:
    """A loose key for matching song titles: lower case letters and digits only."""
    text = unicodedata.normalize("NFKD", title.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"^(?:the|a|an)\s+", "", text)
    return re.sub(r"[^0-9a-z\u0080-￿]+", "", text)


def namesakes(title: str, songs: Sequence[Mapping[str, Any]], credits: str | None = None) -> list[Mapping[str, Any]]:
    """The songs with this title, those by the same people first."""
    key, by = song_key(title), song_key(credits or "")
    found = [song for song in songs if key and song_key(str(song.get("title") or "")) == key]
    return sorted(found, key=lambda song: not by or song_key(str(song.get("credits") or "")) != by)


def suggest_filing(
    name: str | None, songs: Sequence[Mapping[str, Any]] = (), *, artist: str | None = None
) -> dict[str, Any]:
    """Guess song title, credits, version kind and label, and a matching song.

    Returns ``title``, ``credits``, ``kind``, ``label`` (each may be ``None``)
    and ``matchingSongId`` when an existing song's title matches closely. With
    a known ``artist``, only that name before a dash is taken for the credits.
    """
    text = _plain(_EXTENSION.sub("", (name or "").strip()))
    if text and " " not in text and re.search(r"[a-z]", text) and not re.search(r"[A-Z]", text):
        # A file-style name such as "shake-it-off": hyphens were spaces.
        text = " ".join(word.capitalize() for word in re.split(r"[-.]+", text) if word)
    text = _TRACK_NUMBER.sub("", text)
    kind = None
    label = None
    kept_brackets = []
    for match in _BRACKETS.finditer(text):
        inner = " ".join(match.group(1).split())
        if not inner or _NOISE.match(inner):
            continue
        found = _kind_of(inner)
        if found and kind is None:
            kind, label = found, inner[:80]
        elif not found:
            kept_brackets.append(inner)
    text = " ".join(_BRACKETS.sub(" ", text).split())

    credits = _plain(artist) if artist else None
    for separator in _SEPARATORS:
        if separator in text:
            left, right = (part.strip() for part in text.split(separator, 1))
            if left and right:
                found = _kind_of(right)
                if found and kind is None and _VERSION_TAIL.match(right):
                    # "Song - Live at X": the right side names the version.
                    kind, label, text = found, right[:80], left
                elif credits is None or song_key(left) == song_key(credits):
                    credits, text = left, right
                elif song_key(right) == song_key(credits):
                    text = left
            break
    text = _FEATURING.sub("", text).strip(" -–—|:")
    if kind is None:
        found = _kind_of(text)
        if found and song_key(text) != "studio":
            kind = found
            # "Song - Live at X" style tails are a label, not part of the title.
            tail = _LAST_WORDS.search(text)
            if tail and tail.start() > 0:
                label = tail.group(0)[:80]
                text = text[: tail.start()].strip(" -–—|:,")
    title = text[:160] or None

    matching = None
    if title:
        key = song_key(title)
        best = 0.0
        # Of two songs with one title, the one by the same people comes first.
        for song in [*namesakes(title, songs, credits), *songs]:
            other = song_key(str(song.get("title") or ""))
            if not other or not key:
                continue
            ratio = 1.0 if other == key else difflib.SequenceMatcher(None, key, other).ratio()
            if ratio >= _MATCH_RATIO and ratio > best:
                best, matching = ratio, song.get("id")
    return {
        "title": title,
        "credits": credits[:300] if credits else None,
        "kind": kind,
        "label": label,
        "matchingSongId": matching,
    }


def _kind_of(text: str) -> str | None:
    for pattern, kind in _KIND_PATTERNS:
        if pattern.search(text):
            return kind
    return None


__all__ = ["namesakes", "song_key", "suggest_filing"]
