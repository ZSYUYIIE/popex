"""Notes a musician marks as grace notes: written small before the note they lead to, and without a length of their own.

Only the notation changes. The saved score and the MIDI file keep the note where and as long as it was played.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from typing import Any
from xml.etree import ElementTree as ET

from app.playing_techniques import GRACE, NOTE_MARK
from app.spelling import written_octave

#: A grace note leads to a note that starts at most so many beats after it.
LONGEST_LEAD = 0.5
_FINEST = 24


def is_grace(note: Mapping[str, Any]) -> bool:
    return (note.get("technique") or {}).get("played") == GRACE


def leads_to(note: Mapping[str, Any], notes: Iterable[Mapping[str, Any]]) -> float | None:
    """The beat of the plain note of its line that a grace note leads to: one at the same moment, or soon after."""
    starts = [
        other["quantizedBeat"] for other in notes
        if other is not note and other.get("sourceKind") == note.get("sourceKind") and not is_grace(other)
        and note["quantizedBeat"] <= other["quantizedBeat"] <= note["quantizedBeat"] + LONGEST_LEAD
    ]
    return min(starts, default=None)


def _fineness(beat: float) -> int:
    """Into how many parts a beat is divided to have a note there: 1 on the beat, 2 on its half."""
    return next((parts for parts in range(1, _FINEST) if abs(beat * parts - round(beat * parts)) < 1e-6), _FINEST)


def take_graces(notes: Sequence[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[tuple[list[dict[str, Any]], list[str]]]]:
    """The notes that keep a length, and each run of grace notes with the notes it can stand before, nearest pitch first.

    The place the grace notes took goes to the note before them, or to the note they lead to when they stood on the
    simpler place of the two, as a grace note played on the beat does.
    """
    lines: dict[Any, list[dict[str, Any]]] = {}
    for note in notes:
        lines.setdefault(note["sourceKind"], []).append(note)
    taken: set[str] = set()
    changed: dict[str, dict[str, float]] = {}
    runs = []
    for line in lines.values():
        by_target: dict[float, list[dict[str, Any]]] = {}
        for note in line:
            if is_grace(note) and (target := leads_to(note, line)) is not None:
                by_target.setdefault(target, []).append(note)
        for target, graces in by_target.items():
            graces.sort(key=lambda note: (note["quantizedBeat"], note["midiNote"]))
            taken.update(note["id"] for note in graces)
            plain = [note for note in line if note["quantizedBeat"] == target and not is_grace(note)]
            first = graces[0]["quantizedBeat"]
            if first < target and _fineness(first) < _fineness(target):
                for note in plain:
                    changed.setdefault(note["id"], {})["quantizedBeat"] = first
                    # It keeps its length when that ends more simply, unless it was held until the next note.
                    end, moved = note["quantizedEndBeat"], note["quantizedEndBeat"] - (target - first)
                    if _fineness(moved) < _fineness(end) and not any(other["quantizedBeat"] == end for other in line):
                        changed[note["id"]]["quantizedEndBeat"] = moved
            else:
                for note in line:
                    if first < target and note["quantizedEndBeat"] == first and not is_grace(note):
                        changed.setdefault(note["id"], {})["quantizedEndBeat"] = target
            plain.sort(key=lambda note: abs(note["midiNote"] - graces[-1]["midiNote"]))
            runs.append((graces, [note["id"] for note in plain]))
    return [{**note, **changed.get(note["id"], {})} for note in notes if note["id"] not in taken], runs


def write_graces(root: ET.Element, runs: Iterable[tuple[list[dict[str, Any]], list[str]]], tab_parts: Collection[str]) -> None:
    """Put every run before the note it leads to, on both staves of a part with a TAB."""
    for part in root.iter("part"):
        written: dict[tuple[str, str], tuple[ET.Element, ET.Element]] = {}
        for measure in part.iter("measure"):
            head = None
            for element in measure.iter("note"):
                if element.find("chord") is None:
                    head = element
                if name := element.get(NOTE_MARK):
                    written.setdefault((name, element.findtext("staff") or "1"), (measure, head))
        for graces, targets in runs:
            places = [(staff, *written[name, staff]) for name in targets for staff in ("1", "2") if (name, staff) in written]
            if part.get("id") not in tab_parts:
                places = places[:1]
            done = set()
            for staff, measure, head in places:
                if staff in done:
                    continue
                done.add(staff)
                with_tab = staff == "2" and part.get("id") in tab_parts
                shown = [note for note in graces if not with_tab or note["tab"]["status"] == "assigned"]
                for element in _elements(shown, head.findtext("voice") or "1", staff, with_tab):
                    measure.insert(list(measure).index(head), element)


def _elements(graces: Sequence[Mapping[str, Any]], voice: str, staff: str, with_tab: bool) -> list[ET.Element]:
    starts = sorted({note["quantizedBeat"] for note in graces})
    found = []
    for index, note in enumerate(graces):
        element = ET.Element("note", {NOTE_MARK: note["id"]})
        # One grace note has a stroke through its stem; several are beamed and have none.
        ET.SubElement(element, "grace", {"slash": "yes"} if len(starts) == 1 else {})
        if index and graces[index - 1]["quantizedBeat"] == note["quantizedBeat"]:
            ET.SubElement(element, "chord")
        step, alter = note["spelled"]
        pitch = ET.SubElement(element, "pitch")
        ET.SubElement(pitch, "step").text = step
        if alter:
            ET.SubElement(pitch, "alter").text = str(alter)
        ET.SubElement(pitch, "octave").text = str(written_octave(note["midiNote"], alter))
        ET.SubElement(element, "voice").text = voice
        ET.SubElement(element, "type").text = "eighth" if len(starts) == 1 else "16th"
        if note.get("grey") is True:
            ET.SubElement(element, "notehead", color="#949494").text = "normal"
        ET.SubElement(element, "staff").text = staff
        if len(starts) > 1 and element.find("chord") is None and not with_tab:
            at = starts.index(note["quantizedBeat"])
            for number in ("1", "2"):
                ET.SubElement(element, "beam", number=number).text = "begin" if not at else "end" if at == len(starts) - 1 else "continue"
        if with_tab:
            technical = ET.SubElement(ET.SubElement(element, "notations"), "technical")
            ET.SubElement(technical, "string").text = str(note["tab"]["string"])
            ET.SubElement(technical, "fret").text = str(note["tab"]["fret"])
        found.append(element)
    return found
