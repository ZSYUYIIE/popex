"""The title and the artist that a music file carries.

Bought, ripped and exported files nearly always name their song. ``03 Track 3.mp3`` says nothing on a printed page, the
title inside the file does. Some programs write placeholders instead, and old ones wrote other alphabets in a way that
reads as "ÎÒµÄ": then the name of the file is the better one.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import PurePath
import re
from typing import Any
import unicodedata

from app.song_names import suggest_filing

_LONGEST = 200
_PLACEHOLDER = re.compile(
    r"\W*(?:(?:audio\s*)?track|titel|piste|pista|traccia|untitled(?:\s+recording)?|various(?:\s+artists)?"
    r"|unknown(?:\s+(?:title|track|artist|album))?|no\s+(?:title|artist))\W*\d*\W*",
    re.IGNORECASE,
)


def tags_of(probed: Mapping[str, Any]) -> dict[str, str]:
    """``title`` and ``artist`` from what ffprobe says of a file, where they are any good."""
    form = probed.get("format") or {}
    places = [form.get("tags")]
    if form.get("format_name") == "ogg":  # it keeps them with the sound; elsewhere a stream's title is "Stereo"
        places += [stream.get("tags") for stream in probed.get("streams") or () if stream.get("codec_type") == "audio"]
    found: dict[str, str] = {}
    for tags in places:
        for key, value in tags.items() if isinstance(tags, Mapping) else ():
            name = str(key).casefold()
            if name in ("title", "artist") and name not in found and (text := _usable(value)):
                found[name] = text
    return found


def recording_name(file_name: str, tags: Mapping[str, str]) -> str:
    """What to call an uploaded recording: the title in the file, with the version if only the file's name tells it."""
    stem = PurePath(file_name).stem
    title = tags.get("title")
    if not title:
        return stem or "Uploaded media"
    version = suggest_filing(stem)["label"]
    return f"{title} ({version})" if version and suggest_filing(title)["kind"] is None else title


def _usable(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join("".join(" " if unicodedata.category(char) == "Cc" else char for char in value).split())
    if not text or _PLACEHOLDER.fullmatch(text) or _garbled(value):
        return None
    return text[:_LONGEST].rstrip()


def _garbled(text: str) -> bool:
    """Whether another alphabet was read as western letters: hardly a word of any language is mostly accents."""
    if "\ufffd" in text or any("\x80" <= char <= "\x9f" for char in text):
        return True
    foreign = sum("\xa0" <= char <= "\xff" for char in text)
    return foreign >= 3 and foreign > sum(char.isascii() and char.isalpha() for char in text)


__all__ = ["recording_name", "tags_of"]
