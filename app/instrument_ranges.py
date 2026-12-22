"""Instrument range checks for the vocal and bass lines of a saved score.

The check is derived from the score that is shown (corrections included), so
it never changes saved data and follows every pitch correction at once.

A note outside the usual range of the instrument its line comes from is far
more likely to be an octave error or bleed from another instrument than a
real note. Such notes are flagged for review; where moving the note by an
octave lands inside the range and close to its neighbours on the same line,
that octave is offered as a suggestion. Nothing is moved automatically.
"""

from __future__ import annotations

from statistics import median
from typing import Any, Mapping, Sequence

INSTRUMENT_RANGES_VERSION = "instrument-ranges-v1"

_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")

# line source kind -> (instrument, lowest MIDI note, highest MIDI note)
# Voice: a low bass voice's E2 to a soprano's C6, beyond nearly every pop singer.
# Bass: a five-string bass's low B0 to the 24th fret of the G string, G4.
LINE_RANGES: dict[str, tuple[str, int, int]] = {
    "vocals": ("voice", 40, 84),
    "bass": ("bass", 23, 67),
    "mix_bass": ("bass", 23, 67),
}
_INSTRUMENT_LABELS = {"voice": "a singer's", "bass": "a bass guitar's"}

# Neighbours on the same line that set the octave a flagged note probably belongs in.
_NEIGHBOURS = 4
# A suggested octave must land this close to the neighbours' median pitch.
_SUGGESTION_SPAN = 7


def note_name(midi: int) -> str:
    return f"{_NAMES[midi % 12]}{midi // 12 - 1}"


def _suggestion(midi: int, low: int, high: int, neighbours: Sequence[int]) -> int | None:
    if not neighbours:
        return None
    centre = median(neighbours)
    options = [
        midi + 12 * shift
        for shift in (-3, -2, -1, 1, 2, 3)
        if low <= midi + 12 * shift <= high and abs(midi + 12 * shift - centre) <= _SUGGESTION_SPAN
    ]
    if not options:
        return None
    return min(options, key=lambda candidate: (abs(candidate - centre), candidate))


def instrument_range_checks(
    measures: Sequence[Mapping[str, Any]],
    *,
    include_notes: bool = True,
) -> dict[str, Any]:
    """Summarise, per vocal or bass line, the notes outside the instrument's range.

    Returns ``{"version", "lines": [...], "notes": {note id: flag}}``; ``notes``
    is left out when ``include_notes`` is false.
    """
    by_line: dict[str, list[tuple[float, str, int]]] = {}
    for measure in measures:
        for note in measure.get("notes", ()):
            kind = note.get("sourceKind")
            midi = note.get("midiNote")
            if kind not in LINE_RANGES or type(midi) is not int:
                continue
            beat = note.get("quantizedBeat")
            start = float(beat) if isinstance(beat, (int, float)) else 0.0
            by_line.setdefault(kind, []).append((start, str(note.get("id")), midi))

    lines: list[dict[str, Any]] = []
    flags: dict[str, dict[str, Any]] = {}
    for kind in LINE_RANGES:
        members = sorted(by_line.get(kind, ()))
        if not members:
            continue
        instrument, low, high = LINE_RANGES[kind]
        inside = [index for index, item in enumerate(members) if low <= item[2] <= high]
        above = below = suggested = 0
        for index, (_start, note_id, midi) in enumerate(members):
            if low <= midi <= high:
                continue
            position = "above" if midi > high else "below"
            if position == "above":
                above += 1
            else:
                below += 1
            before = [members[other][2] for other in inside if other < index][-_NEIGHBOURS:]
            after = [members[other][2] for other in inside if other > index][:_NEIGHBOURS]
            target = _suggestion(midi, low, high, before + after)
            if target is not None:
                suggested += 1
            flags[note_id] = {
                "instrument": instrument,
                "position": position,
                "limitName": note_name(high if position == "above" else low),
                "suggestedMidi": target,
                "suggestedName": note_name(target) if target is not None else None,
            }
        lines.append(
            {
                "sourceKind": kind,
                "instrument": instrument,
                "lowestName": note_name(low),
                "highestName": note_name(high),
                "noteCount": len(members),
                "aboveCount": above,
                "belowCount": below,
                "suggestedCount": suggested,
            }
        )
    result: dict[str, Any] = {"version": INSTRUMENT_RANGES_VERSION, "lines": lines}
    if include_notes:
        result["notes"] = flags
    return result


def range_check_warnings(checks: Mapping[str, Any]) -> list[str]:
    """One plain sentence per line with notes outside its instrument's range."""
    warnings = []
    for line in checks.get("lines", ()):
        outside = line["aboveCount"] + line["belowCount"]
        if not outside:
            continue
        who = _INSTRUMENT_LABELS[line["instrument"]]
        line_name = "vocal line" if line["instrument"] == "voice" else "bass line"
        sides = []
        if line["aboveCount"]:
            sides.append(f"{line['aboveCount']} above {line['highestName']}")
        if line["belowCount"]:
            sides.append(f"{line['belowCount']} below {line['lowestName']}")
        one = outside == 1
        sentence = (
            f"{outside} {line_name} note{'' if one else 's'} {'falls' if one else 'fall'} outside "
            f"{who} usual range ({' and '.join(sides)}); {'it is' if one else 'they are'} probably "
            "an octave error or another instrument bleeding into the line, so check against the recording."
        )
        if line["suggestedCount"]:
            count = line["suggestedCount"]
            sentence += (
                " It has a suggested octave that fits the notes around it."
                if one
                else f" {count} of them {'has' if count == 1 else 'have'} a suggested octave "
                "that fits the notes around them."
            )
        warnings.append(sentence)
    return warnings


__all__ = [
    "INSTRUMENT_RANGES_VERSION",
    "LINE_RANGES",
    "instrument_range_checks",
    "note_name",
    "range_check_warnings",
]
