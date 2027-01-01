"""What a typed chord name says: the kind of chord and the degrees added to it, changed in it or left out.

Musicians write much more than the draft does: ``C7#9``, ``Gm9(b5)``, ``Dadd9``, ``A7sus4``, ``E7alt``. MusicXML has names
for some thirty kinds of chord and ``degree`` elements for the rest. Only names understood in full are read; anything else
stays words, exactly as typed.
"""

from __future__ import annotations

import re
from typing import NamedTuple


class Degree(NamedTuple):
    """One note of a chord that its kind does not say: its number, its alteration, and ``add``, ``alter`` or ``subtract``.

    The alteration of an added one counts from a dominant chord, as in MusicXML: an added 7 is a minor seventh.
    """

    value: int
    alter: int
    type: str


_MAJOR, _MINOR = ("maj", "Maj", r"ma(?=\d)", "M", "Δ", "△", "∆"), ("min", "mi", "m", "-")
_HIGHEST = {"": 0, "7": 7, "9": 9, "11": 11, "13": 13}
_DOMINANT = {"5": "power", "7": "dominant", "9": "dominant-ninth", "11": "dominant-11th", "13": "dominant-13th"}
_MAJORS = {"7": "major-seventh", "9": "major-ninth", "11": "major-11th", "13": "major-13th"}
_MINORS = {"": "minor", "6": "minor-sixth", "7": "minor-seventh", "9": "minor-ninth", "11": "minor-11th", "13": "minor-13th"}
_MORE = re.compile(r"sus2sus4|sus24|sus[24]?|add[#b]?(?:2|4|6|9|11|13)|(?:no|omit)[35]|alt|[#b+](?:5|9|11|13)|9|11|13")
_START = re.compile(
    rf"(?:(?P<major>{'|'.join(_MAJOR)})|(?P<minor>{'|'.join(_MINOR)})(?P<with>(?:{'|'.join(_MAJOR)})(?:7|9|11|13))?)?"
    r"(?P<number>6/9|69|5(?!\d)|6|7|9|11|13)?"
)


def read_kind(suffix: str) -> tuple[str, tuple[Degree, ...]] | None:
    """The MusicXML kind and the further degrees of what follows a chord's root, or ``None`` if any of it is unknown."""
    if suffix.count("(") != suffix.count(")") or re.search(r"\(\s*\)|\([^()]*\(|,\s*[,)]|,\s*$", suffix):
        return None
    text = re.sub(r"[(),\s]", "", suffix.replace("♯", "#").replace("♭", "b"))
    if text == "2":
        return "major", (Degree(2, 0, "add"),)
    start = _START.match(text)
    minor, major, above, number = start["minor"], start["major"], start["with"], start["number"] or ""
    rest = text[start.end() :]
    if minor and above:
        if number:
            return None
        number = re.sub(r"\D", "", above)
    more = _MORE.findall(rest)
    if "".join(more) != rest or len(set(more)) != len(more):
        return None
    if number == "5" and (major or minor) or suffix.startswith("(") and number:
        return None  # C(9) leaves open whether the seventh sounds
    degrees: list[Degree] = []
    if number in ("6/9", "69"):
        number = "6"
        degrees.append(Degree(9, 0, "add"))
    highest = _HIGHEST.get(number, 0)
    if minor and above:
        kind = "major-minor"
        degrees += [Degree(value, 0, "add") for value in (9, 11, 13) if value <= highest]
    elif minor:
        kind = _MINORS[number]
    elif major and number != "6":
        # A triangle alone is a major seventh; a bare "maj" is a plain major chord.
        kind = _MAJORS.get(number) or ("major-seventh" if major in ("Δ", "△", "∆") else "major")
        highest = max(highest, 7 if kind == "major-seventh" else 0)
    else:
        kind = "major-sixth" if number == "6" else _DOMINANT.get(number, "major")
    for item in more:
        if item.startswith("sus"):
            if minor or not kind.startswith(("major", "dominant")) or kind == "major-sixth":
                return None
            seventh = [Degree(7, 1 if kind in _MAJORS.values() else 0, "add")] if highest else []
            degrees = [*seventh, *(Degree(value, 0, "add") for value in (9, 13) if value <= highest), *degrees]
            kind = "suspended-second" if item == "sus2" else "suspended-fourth"
            if item in ("sus24", "sus2sus4"):
                degrees.append(Degree(2, 0, "add"))
        elif item == "alt":
            if kind != "dominant" and (kind, highest) != ("major", 0):
                return None
            kind, highest = "dominant", 7
            degrees += [Degree(5, 1, "alter"), Degree(9, -1, "add"), Degree(9, 1, "add")]
        elif item.startswith(("no", "omit")):
            degrees.append(Degree(int(item[-1]), 0, "subtract"))
        else:
            added = item.startswith("add")
            sign, value = re.fullmatch(r"(?:add)?([#b+]?)(\d+)", item).groups()
            if not added and (not sign and not re.search(rf"[(,\s]{value}", suffix) or sign != "b" and sign != "#" and not highest):
                return None  # C713, C(9), C+9
            value, alter = int(value), {"": 0, "b": -1}.get(sign, 1)
            there = value == 5 or not added and value <= highest
            if not alter and (there or value <= highest):
                return None  # said already
            degrees.append(Degree(value, alter, "alter" if there else "add"))
    if len(set(degrees)) != len(degrees):
        return None
    if kind == "minor-seventh" and Degree(5, -1, "alter") in degrees:
        kind = "half-diminished"
        degrees.remove(Degree(5, -1, "alter"))
    return kind, tuple(degrees)


__all__ = ["Degree", "read_kind"]
