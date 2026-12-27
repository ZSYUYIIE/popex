"""Whether two links lead to the same video, however they were copied."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any
from urllib.parse import parse_qs, urlsplit

_FOLDERS = {"shorts", "live", "embed", "v"}


def video_of(url: str) -> str:
    """The video a link leads to. ``youtu.be/x``, ``watch?v=x&t=30`` and ``shorts/x`` are the same one."""
    parts = urlsplit(url)
    host, steps = (parts.hostname or "").rstrip("."), [step for step in parts.path.split("/") if step]
    if host == "youtu.be" and steps:
        return steps[0]
    if host == "youtube.com" or host.endswith(".youtube.com"):
        if steps == ["watch"] and (video := parse_qs(parts.query).get("v")):
            return video[0]
        if len(steps) > 1 and steps[0] in _FOLDERS:
            return steps[1]
    return url


def earlier_link(url: str, records: Iterable[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The recording that was, or is being, fetched from the same video. One that failed does not count."""
    video = video_of(url)
    for record in records:
        if record["source_type"] == "url" and "failed" not in (record["status"], record["preparation_status"]):
            if record["source_url"] and video_of(record["source_url"]) == video:
                return record
    return None


__all__ = ["earlier_link", "video_of"]
