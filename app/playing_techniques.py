"""How a note is played, as a musician writes it: short, accented or, on strings with frets, tapped, bent, slid and so on.

Nothing here is heard in a recording. A note can carry ``technique``, a mapping of ``played``, how the note itself is struck
or held, and ``into``, how it goes on: how the hand gets to the next note on the same string, or a slur to the next note
of its line. Slurs are for notes without a tablature, all but the articulations for those with one.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from typing import Any
from xml.etree import ElementTree as ET

#: Signs at the head of any note: where MusicXML keeps each, its name there and what it says more.
_SIGNS: dict[str, tuple[str | None, str, dict[str, str]]] = {
    "staccato": ("articulations", "staccato", {}),
    "tenuto": ("articulations", "tenuto", {}),
    "accent": ("articulations", "accent", {}),
    "marcato": ("articulations", "strong-accent", {"type": "up"}),
    "fermata": (None, "fermata", {"type": "upright"}),
    "trill": ("ornaments", "trill-mark", {}),
    "mordent": ("ornaments", "mordent", {}),
    "upper_mordent": ("ornaments", "inverted-mordent", {}),
    "turn": ("ornaments", "turn", {}),
}
ARTICULATIONS = tuple(_SIGNS)
#: The end of a note is what is held, so this sign stands at the last of its tied pieces.
_AT_THE_END = frozenset({"fermata"})
GRACE = "grace"
#: Of every note, whatever plays it. See :mod:`app.grace_notes` for the last one.
FOR_ANY_NOTE = (*ARTICULATIONS, GRACE)
PLAYED = (*FOR_ANY_NOTE, "tap", "palm_mute", "muted", "harmonic", "vibrato", "bend_half", "bend_full")
SLUR = "slur"
INTO_NEXT = ("legato", "slide", SLUR)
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
    """Whether the note can be played so: every note can be short, accented or a grace note, only a fretted one bent or tapped."""
    if note.get("tab"):
        return technique["into"] != SLUR
    return technique["into"] in (None, SLUR) and technique["played"] in (None, *FOR_ANY_NOTE)


def as_it_fits(technique: Mapping[str, Any], note: Mapping[str, Any]) -> dict[str, str | None]:
    """The technique as this note can have it: a slur on strings is a hammer-on or pull-off, and the other way round.

    A line can be given a TAB, or lose it, after the musician wrote how its notes are played.
    """
    played, into = technique["played"], technique["into"]
    if note.get("tab"):
        return {"played": played, "into": "legato" if into == SLUR else into}
    return {"played": played if played in FOR_ANY_NOTE else None, "into": SLUR if into in (SLUR, "legato") else None}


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


def _soon_after(note: Mapping[str, Any], beat: float) -> bool:
    return note["quantizedBeat"] < beat <= note["quantizedEndBeat"] + _LONGEST_GAP


def next_in_line(note: Mapping[str, Any], notes: Iterable[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The note of the same line that starts next, if that is soon enough to be slurred to."""
    after = [other for other in notes if other.get("sourceKind") == note.get("sourceKind") and not other.get("tab")
             and other["quantizedBeat"] > note["quantizedBeat"]]
    found = min(after, key=lambda other: other["quantizedBeat"], default=None)
    return found if found is not None and _soon_after(note, found["quantizedBeat"]) else None


def written_slurs(notes: Iterable[Mapping[str, Any]]) -> list[list[list[str]]]:
    """Each run of slurred notes: for every moment in it the notes that start there, highest first."""
    lines: dict[str | None, dict[float, list[Mapping[str, Any]]]] = {}
    for note in notes:
        if not note.get("tab"):
            lines.setdefault(note.get("sourceKind"), {}).setdefault(note["quantizedBeat"], []).append(note)
    slurs = []
    for by_start in lines.values():
        starts, run = sorted(by_start), []
        for start, following in zip(starts, [*starts[1:], None]):
            goes_on = following is not None and any(
                (note.get("technique") or {}).get("into") == SLUR and _soon_after(note, following) for note in by_start[start]
            )
            if goes_on or run:
                run.append([note["id"] for note in sorted(by_start[start], key=lambda note: -note["midiNote"])])
            if not goes_on and run:
                slurs.append(run)
                run = []
    return slurs


def write_slurs(root: ET.Element, slurs: Iterable[list[list[str]]]) -> None:
    """Draw each slur from the first written note of its run to the last, for each hand that plays two or more of them.

    A file is read from front to back, and the lower hand of a bar stands after the upper one. A run that only crosses
    from hand to hand is one slur if its end stands after its start there, and has none otherwise.
    """
    for part in root.iter("part"):
        written: dict[str, list[tuple[int, ET.Element]]] = {}
        for place, element in enumerate(part.iter("note")):
            if name := element.get(NOTE_MARK):
                written.setdefault(name, []).append((place, element))
        found = []
        for run in slurs:
            hands: dict[str | None, list[list[tuple[int, ET.Element]]]] = {None: []}
            for names in run:
                here: dict[str | None, list[tuple[int, ET.Element]]] = {}
                for name in names:
                    if name in written:
                        here.setdefault(None, written[name])
                        here.setdefault(written[name][0][1].findtext("staff") or "1", written[name])
                for hand, elements in here.items():
                    hands.setdefault(hand, []).append(elements)
            across = hands.pop(None)
            own = [moments for moments in hands.values() if len(moments) > 1]
            found += [(moments[0][0], moments[-1][-1]) for moments in own or ([across] if len(across) > 1 else [])]
        ends: list[int] = []  # by number: where the last slur with it stops
        for (start, head), (stop, tail) in sorted(found, key=lambda item: item[0][0]):
            number = next((at for at, until in enumerate(ends) if until < start), len(ends))
            if stop < start or number == 6:  # MusicXML tells six apart
                continue
            ends[number:number + 1] = [stop]
            ET.SubElement(_notations(head), "slur", number=str(number + 1), type="start")
            ET.SubElement(_notations(tail), "slur", number=str(number + 1), type="stop")


def written_techniques(notes: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """What to write at the notes of one part, by note: ``played``, and the joins that stop and start there, with the note at their other end."""
    part = list(notes)
    marks: dict[str, dict[str, Any]] = {}

    def at(note: Mapping[str, Any]) -> dict[str, Any]:
        return marks.setdefault(note["id"], {"played": None, "stops": [], "starts": []})

    for note in part:
        technique = note.get("technique")
        if not technique:
            continue
        if technique["played"] and technique["played"] not in FOR_ANY_NOTE:
            at(note)["played"] = technique["played"]
        target = next_on_string(note, part) if technique["into"] else None
        if target is None:
            continue
        # Strings sound at the same time, so the string tells their lines apart. MusicXML counts up to 6.
        number = (note["tab"]["string"] - 1) % 6 + 1
        name = "slide" if technique["into"] == "slide" else "hammer-on" if target["tab"]["fret"] > note["tab"]["fret"] else "pull-off"
        at(note)["starts"].append((name, number, target["id"]))
        at(target)["stops"].append((name, number, note["id"]))
    return marks


def write_articulations(root: ET.Element, articulations: Mapping[str, str], tab_parts: Collection[str]) -> None:
    """Add the sign of each note where it starts or ends, once for a chord, and on the staff beside a TAB."""
    for part in root.iter("part"):
        for measure in part.iter("measure"):
            head, said = None, set()
            for element in measure.iter("note"):
                if element.find("chord") is None:
                    head, said = element, set()
                sign = articulations.get(element.get(NOTE_MARK, ""))
                if (sign is None or sign in said or element.find("tie[@type='start']" if sign in _AT_THE_END else "tie[@type='stop']") is not None
                        or (part.get("id") in tab_parts and element.findtext("staff") == "2")):
                    continue
                said.add(sign)
                group, name, more = _SIGNS[sign]
                place = _notations(head)
                if group is not None:
                    found = place.find(group)
                    place = ET.SubElement(place, group) if found is None else found
                ET.SubElement(place, name, more)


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
        for element, kind, join, number, other in joins:
            if (other, staff) not in chains:  # a grace note stands on the TAB only if the note it leads to does
                continue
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
