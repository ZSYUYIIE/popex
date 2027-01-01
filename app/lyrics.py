"""Lyrics a musician types under the melody, one bar at a time: ``hel-lo my _ friend``.

Nothing here is heard in a recording. A bar can carry ``lyrics``, one line of text in which each syllable belongs to the
next note of the melody that starts in the bar. A hyphen parts the syllables of a word, also at the end of a bar whose
word goes on in the next one, and ``_`` is a note on which the syllable before it is still sung.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from xml.etree import ElementTree as ET

from app.playing_techniques import NOTE_MARK

LYRICS_KEY = "lyrics"
MAX_BAR_LYRICS = 200
HELD = "_"
#: The lines that can be the melody, the sung one first.
_MELODY_LINES = ("vocals", "mix_melody", "full_mix")


def clean_bar_lyrics(value: Any) -> str | None:
    """One line of 1 to 200 characters, or ``None`` for none; raises ``ValueError``."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Lyrics must be text.")
    text = " ".join(value.split())
    if len(text) > MAX_BAR_LYRICS or not text.isprintable() or any(sign in text for sign in "<>|"):
        raise ValueError(f"The lyrics of a bar are one line of at most {MAX_BAR_LYRICS} characters.")
    return text or None


def is_bar_lyrics(value: Any) -> bool:
    """Whether a saved bar holds its lyrics as they were cleaned."""
    try:
        return value is not None and clean_bar_lyrics(value) == value
    except ValueError:
        return False


def syllables(text: str) -> list[tuple[str, bool]]:
    """Each syllable, and whether its word goes on after it. ``HELD`` stands for itself."""
    found: list[tuple[str, bool]] = []
    for word in text.split():
        parts = word.split("-")
        for index, part in enumerate(parts):
            if part:
                found.append((part, index < len(parts) - 1))
    return found


def melody_line(notes: Iterable[Mapping[str, Any]]) -> str | None:
    """The line of the score that lyrics are sung to."""
    lines = {note.get("sourceKind") for note in notes}
    return next((line for line in _MELODY_LINES if line in lines), None)


def sung_moments(notes: Sequence[Mapping[str, Any]], meter: int) -> dict[int, list[list[str]]]:
    """For each bar the moments at which the melody has a new note, each with its notes, highest first."""
    line = melody_line(notes)
    moments: dict[float, list[Mapping[str, Any]]] = {}
    for note in notes:
        if note.get("sourceKind") == line:
            moments.setdefault(note["quantizedBeat"], []).append(note)
    bars: dict[int, list[list[str]]] = {}
    for beat in sorted(moments):
        names = [note["id"] for note in sorted(moments[beat], key=lambda note: -note["midiNote"])]
        bars.setdefault(int(beat // meter), []).append(names)
    return bars


def write_lyrics(root: ET.Element, lyrics: Mapping[int, str], bars: Mapping[int, Sequence[Sequence[str]]]) -> None:
    """Add the syllables to the finished notes. What a bar has too much stands at its last note, so nothing is lost."""
    heads: dict[str, ET.Element] = {}
    for measure in root.iter("measure"):
        head = None
        for element in measure.iter("note"):
            if element.find("chord") is None:
                head = element
            if name := element.get(NOTE_MARK):
                heads.setdefault(name, head)
    goes_on = False
    for index in sorted(lyrics):
        if index - 1 not in lyrics:
            goes_on = False
        places = [head for names in bars.get(index, ()) if (head := next((heads[name] for name in names if name in heads), None)) is not None]
        sung = syllables(lyrics[index])
        if not places:
            continue
        if len(sung) > len(places):
            rest = [item for item in sung[len(places) - 1:] if item[0] != HELD]
            text = "".join(part + ("-" if more else " ") for part, more in rest).strip(" -")
            sung = sung[: len(places) - 1] + [(text, rest[-1][1])] if rest else sung[: len(places)]
        for at, (head, (text, more)) in enumerate(zip(places, sung)):
            if text == HELD:
                continue
            lyric = ET.SubElement(head, "lyric", number="1")
            ET.SubElement(lyric, "syllabic").text = ("middle" if more else "end") if goes_on else "begin" if more else "single"
            ET.SubElement(lyric, "text").text = text
            if not more and at + 1 < len(sung) and sung[at + 1][0] == HELD:
                ET.SubElement(lyric, "extend")
            goes_on = more
