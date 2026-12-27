"""The name a downloaded score carries: inside the file, and as the name of the file."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote

_LONGEST_TITLE = 160
_LONGEST_FILE_NAME = 100
_FALLBACK = "Draft score"
# Not allowed in file names on Windows, macOS or Linux, or awkward in a shell.
_FORBIDDEN = re.compile(r'[\\/:*?"<>|]+')
_RESERVED = re.compile(r"(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\..*)?\Z", re.IGNORECASE)


def _one_line(value: Any) -> str:
    """Text without control, invisible and unpaired characters, on one line."""
    if not isinstance(value, str):
        return ""
    kept = "".join(" " if unicodedata.category(char) in {"Cc", "Zl", "Zp"} else char for char in value)
    return " ".join("".join(char for char in kept if unicodedata.category(char) not in {"Cf", "Cs", "Co", "Cn"}).split())


def score_title(record: Mapping[str, Any], song: Mapping[str, Any] | None = None) -> str:
    """The song's name in the library with the name of this version, otherwise the recording's."""
    title = _one_line((song or {}).get("title"))
    if title:
        label = _one_line(record.get("version_label"))
        title = f"{title} ({label})" if label else title
    else:
        title = _one_line(record.get("title")) or _one_line(PurePosixPath(str(record.get("original_filename") or "")).stem)
    return (title or _FALLBACK)[:_LONGEST_TITLE].rstrip()


def score_by(record: Mapping[str, Any], song: Mapping[str, Any] | None = None) -> str | None:
    """Who the song is by: its credits in the library, otherwise the artist in the uploaded file; never a video's channel."""
    by = _one_line((song or {}).get("credits"))
    if not by and record.get("original_filename"):
        by = _one_line(record.get("uploader"))
    return by[:_LONGEST_TITLE].rstrip() or None


def file_name(title: str, suffix: str, *details: str) -> str:
    """``Title - detail.suffix`` that every common system can store."""
    stem = " - ".join(part for part in (_FORBIDDEN.sub(" ", _one_line(text)) for text in (title, *details)) if part.strip())
    stem = " ".join(stem.split())[:_LONGEST_FILE_NAME].strip(" .")
    if not stem or _RESERVED.match(stem):
        stem = f"{_FALLBACK} {stem}".strip()
    return f"{stem}.{suffix}"


def content_disposition(name: str) -> str:
    """The download header: plain letters for old programs, the full name for the others."""
    # A clarinet in B♭ is not one in B.
    plain = unicodedata.normalize("NFKD", name.replace("♭", "b").replace("♯", " sharp")).encode("ascii", "ignore").decode("ascii")
    plain = " ".join(re.sub(r'["\\%;]', " ", plain).split())
    if not re.search(r"[A-Za-z0-9]", plain.rpartition(".")[0]):
        plain = f"{_FALLBACK}.{name.rpartition('.')[2]}"
    header = f'attachment; filename="{plain}"'
    return header if plain == name else f"{header}; filename*=UTF-8''{quote(name, safe='')}"


__all__ = ["content_disposition", "file_name", "score_by", "score_title"]
