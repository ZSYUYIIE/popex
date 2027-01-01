"""How a note is played, as a musician writes it: short, accented or, on strings with frets, tapped, bent, slid and so on.

Nothing here is heard in a recording. A note can carry ``technique``, a mapping of ``played``, how the note itself is struck
or held, and ``into``, how the hand gets from it to the next note on the same string. All but the articulations are for
notes of a guitar or bass part only.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from typing import Any
from xml.etree import ElementTree as ET

ARTICULATIONS = ("staccato", "tenuto", "accent")
PLAYED = (*ARTICULATIONS, "tap", "palm_mute", "muted", "harmonic", "vibrato", "bend_half", "bend_full")
INTO_NEXT = ("legato", "slide")
#: A hand still connects two notes when the first was heard to end so many beats before the second starts.
_LONGEST_GAP = 2.0
#: Names a note of the score on its MusicXML notes until :func:`write_techniques` has read it. Never exported.
NOTE_MARK = "popex-note"


def technique_of(value: Any) -> dict[str, str | None]:
    """``{played, into}`` after checking; raises ``ValueError``."""
    if not isinstance(value, Mapping) or set(value) != {"played", "into"}:
        raise ValueError("A technique says how the note is played and how it goes on.")
    for key, known in (("played", PLAYED), ("into", INTO_NEXT)):
        if value[key] is not None and (not isinstance(value[key], str) or value[key] not in known):
            raise ValueError("This playing technique is not supported.")
    return {"played": value["played"], "into": value["into"]}


def fits(technique: Mapping[str, Any], note: Mapping[str, Any]) -> bool:
    """Whether the note can be played so: every note can be short or accented, and only a fretted one bent or tapped."""
    return bool(note.get("tab")) or (technique["into"] is None and technique["played"] in (None, *ARTICULATIONS))


def is_written(note: Mapping[str, Any]) -> bool:
    """Whether the ``technique`` of a saved note is well formed, says anything and fits the note."""
    try:
        technique = technique_of(note["technique"])
    except ValueError:
        return False
    return any(technique.values()) and fits(technique, note)


def set_technique(note: dict[str, Any], played: str | None, into: str | None) -> None:
    """Plain notes carry no ``technique`` at all, as in scores from before there were any."""
    if played or into:
        note["technique"] = {"played": played, "into": into}
    else:
        note.pop("technique", None)


def next_on_string(note: Mapping[str, Any], notes: Iterable[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The note that the hand reaches from ``note``: the next one on its string, soon after and at another fret."""
    tab = note.get("tab")
    if not tab or tab["status"] != "assigned":
        return None
    after = [
        other for other in notes
        if other.get("tab") and other["tab"]["status"] == "assigned"
        and (other["tab"]["instrument"], other["tab"]["string"]) == (tab["instrument"], tab["string"])
        and other["quantizedBeat"] > note["quantizedBeat"]
    ]
    found = min(after, key=lambda other: other["quantizedBeat"], default=None)
    if found is None or found["tab"]["fret"] == tab["fret"] or found["quantizedBeat"] > note["quantizedEndBeat"] + _LONGEST_GAP:
        return None
    return found


def written_techniques(notes: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """What to write at the notes of one part, by note: ``played``, and the joins that stop and start there."""
    part = list(notes)
    marks: dict[str, dict[str, Any]] = {}

    def at(note: Mapping[str, Any]) -> dict[str, Any]:
        return marks.setdefault(note["id"], {"played": None, "stops": [], "starts": []})

    for note in part:
        technique = note.get("technique")
        if not technique:
            continue
        if technique["played"] and technique["played"] not in ARTICULATIONS:
            at(note)["played"] = technique["played"]
        target = next_on_string(note, part) if technique["into"] else None
        if target is None:
            continue
        # Strings sound at the same time, so the string tells their lines apart. MusicXML counts up to 6.
        number = (note["tab"]["string"] - 1) % 6 + 1
        name = "slide" if technique["into"] == "slide" else "hammer-on" if target["tab"]["fret"] > note["tab"]["fret"] else "pull-off"
        at(note)["starts"].append((name, number))
        at(target)["stops"].append((name, number))
    return marks


def write_articulations(root: ET.Element, articulations: Mapping[str, str], tab_parts: Collection[str]) -> None:
    """Add the sign of each short, held or accented note where it starts, once for a chord, and on the staff beside a TAB."""
    for part in root.iter("part"):
        for measure in part.iter("measure"):
            head, said = None, set()
            for element in measure.iter("note"):
                if element.find("chord") is None:
                    head, said = element, set()
                sign = articulations.get(element.get(NOTE_MARK, ""))
                if (sign is None or sign in said or element.find("tie[@type='stop']") is not None
                        or (part.get("id") in tab_parts and element.findtext("staff") == "2")):
                    continue
                said.add(sign)
                notations = _notations(head)
                found = notations.find("articulations")
                ET.SubElement(ET.SubElement(notations, "articulations") if found is None else found, sign)


def write_techniques(part: ET.Element, marks: Mapping[str, Mapping[str, Any]]) -> None:
    """Add the marks to the finished notes of one fretted part, whose ``NOTE_MARK`` names the note of the score.

    A long note can stand as several tied ones: it is struck at the first and goes on from the last. Joins are drawn on both
    staves. How a note is played stands at the strings, or on the staff for a note that has no place on them.
    """
    chains: dict[tuple[str, str], list[ET.Element]] = {}
    for element in part.iter("note"):
        if name := element.attrib.pop(NOTE_MARK, None):
            chains.setdefault((name, element.findtext("staff") or "1"), []).append(element)
    for (name, staff), chain in chains.items():
        found = marks.get(name)
        if found is None:
            continue
        joins = [(chain[0], "stop", *join) for join in found["stops"]] + [(chain[-1], "start", *join) for join in found["starts"]]
        for element, kind, join, number in joins:
            if join == "slide":
                ET.SubElement(_notations(element), "slide", {"number": str(number), "type": kind, "line-type": "solid"})
                continue
            ET.SubElement(_notations(element), "slur", number=str(number), type=kind)
            if staff == "2":
                sign = ET.SubElement(_technical(element), join, number=str(number), type=kind)
                if kind == "start":
                    sign.text = join[0].upper()
        if staff == "2" or (name, "2") not in chains:
            _write_played(chain, found["played"])
    muted = {element for (name, staff), chain in chains.items() for element in chain
             if marks.get(name, {}).get("played") == "palm_mute" and (staff == "2" or (name, "2") not in chains)}
    if muted:
        for measure in part.iter("measure"):
            _write_palm_mutes(measure, muted)


def _notations(note: ET.Element) -> ET.Element:
    found = note.find("notations")
    return ET.SubElement(note, "notations") if found is None else found


def _technical(note: ET.Element) -> ET.Element:
    notations = _notations(note)
    found = notations.find("technical")
    return ET.SubElement(notations, "technical") if found is None else found


def _write_played(chain: list[ET.Element], played: str | None) -> None:
    if played in {"tap", "harmonic"}:
        ET.SubElement(_technical(chain[0]), played)
    elif played in {"bend_half", "bend_full"}:
        bend = ET.SubElement(_technical(chain[0]), "bend")
        ET.SubElement(bend, "bend-alter").text = "1" if played == "bend_half" else "2"
    elif played == "vibrato":
        for element in chain:
            ornaments = ET.SubElement(_notations(element), "ornaments")
            for kind in ("start", "stop"):
                ET.SubElement(ornaments, "wavy-line", type=kind, number="1")
    elif played == "muted":
        for element in chain:
            head = element.find("notehead")
            if head is None:
                head = ET.Element("notehead")
                element.insert(list(element).index(element.find("staff")), head)
            head.text = "x"


def _write_palm_mutes(measure: ET.Element, muted: set[ET.Element]) -> None:
    """``P.M.`` and dashes from the first to the last palm-muted note in a row. Each bar says it anew."""
    runs: dict[str | None, tuple[ET.Element, ET.Element, str]] = {}
    found: list[tuple[ET.Element, ET.Element, str]] = []
    onset = None
    for element in list(measure):
        if element.tag != "note" or element.find("rest") is not None:
            continue
        voice = element.findtext("voice")
        if element.find("chord") is None:
            onset = element
            sounding: list[ET.Element] = []
        sounding.append(element)
        if element in muted:
            first = runs[voice][0] if voice in runs else onset
            runs[voice] = (first, element, element.findtext("staff") or "1")
        elif len(sounding) == 1 or not any(item in muted for item in sounding):
            if voice in runs:
                found.append(runs.pop(voice))
    found.extend(runs.values())
    for first, last, staff in found:
        children = list(measure)
        end = children.index(last) + 1
        while end < len(children) and children[end].find("chord") is not None:
            end += 1
        measure.insert(end, _palm_mute("stop", staff))
        measure.insert(children.index(first), _palm_mute("start", staff))


def _palm_mute(kind: str, staff: str) -> ET.Element:
    direction = ET.Element("direction", placement="above")
    if kind == "start":
        ET.SubElement(ET.SubElement(direction, "direction-type"), "words").text = "P.M."
    ET.SubElement(ET.SubElement(direction, "direction-type"), "dashes", type=kind, number="1")
    ET.SubElement(direction, "staff").text = staff
    return direction
