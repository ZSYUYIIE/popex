"""Words a musician writes at the start of a bar: "rit.", "let ring", "mf".

Nothing here is heard in a recording. A bar can carry ``words``, one line of text. When the line starts with
a dynamic mark, the mark stands under every part; the words themselves stand once, above the first part.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from xml.etree import ElementTree as ET

WORDS_KEY = "words"
MAX_BAR_WORDS = 60
DYNAMICS = frozenset(
    {"ppp", "pp", "p", "mp", "mf", "f", "ff", "fff", "sf", "sfz", "fp", "fz", "sfp", "rf", "rfz"}
)


def clean_bar_words(value: Any) -> str | None:
    """One line of 1 to 60 characters, or ``None`` for none; raises ``ValueError``."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("The words at a bar must be text.")
    text = " ".join(value.split())
    if len(text) > MAX_BAR_WORDS or not text.isprintable() or "<" in text or ">" in text:
        raise ValueError(f"The words at a bar are one line of at most {MAX_BAR_WORDS} characters.")
    return text or None


def is_bar_words(value: Any) -> bool:
    """Whether a saved bar holds its words as they were cleaned."""
    try:
        return value is not None and clean_bar_words(value) == value
    except ValueError:
        return False


def dynamic_and_words(text: str) -> tuple[str | None, str | None]:
    """``"mf cresc."`` is the dynamic ``mf`` and the words ``cresc.``; a word that is no dynamic stays a word."""
    first, _space, rest = text.partition(" ")
    mark = first.rstrip(",")
    return (mark, rest or None) if mark in DYNAMICS else (None, text)


def write_bar_words(root: ET.Element, words: Mapping[int, str]) -> None:
    """Add the words of each bar (by index) to a finished partwise score, before the first note of the bar."""
    for number, part in enumerate(root.iter("part")):
        bars = part.findall("measure")
        for index, text in words.items():
            mark, said = dynamic_and_words(text)
            bar, written = bars[index], []
            if said and not number:
                written.append(ET.Element("direction", placement="above"))
                # Slanted, as such words are printed; the page tells them from chords written as text by it.
                ET.SubElement(ET.SubElement(written[-1], "direction-type"), "words", {"font-style": "italic"}).text = said
            if mark:
                written.append(ET.Element("direction", placement="below"))
                ET.SubElement(ET.SubElement(ET.SubElement(written[-1], "direction-type"), "dynamics"), mark)
            place = next((at for at, item in enumerate(bar) if item.tag in ("note", "backup", "forward")), len(bar))
            for item in reversed(written):
                bar.insert(place, item)
