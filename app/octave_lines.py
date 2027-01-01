"""``8va`` lines over passages far above the staff, so that they can be read without counting ledger lines.

Only the sheet changes: MusicXML keeps the pitch of every note and says where it is written an octave lower.
"""

from __future__ import annotations

from collections.abc import Iterator
from xml.etree import ElementTree as ET

_STEPS = "CDEFGAB"
#: A clef's sign, and the place of its top line, counted in steps from C0.
_TOP_LINE = {"G": 5 * 7 + 3, "F": 3 * 7 + 5}
#: Steps above the top line: a note on the fourth ledger line, one on the second, and the middle space of the staff,
#: below which a note would stand under the staff once it is written an octave lower.
_FAR, _HIGH, _STAYS = 8, 4, -3
#: So many moments of a passage must be far above the staff.
_MOMENTS = 3
_BELOW_ALL = -99


def write_octave_lines(root: ET.Element) -> None:
    for part in root.iter("part"):
        for staff, top in _top_lines(part).items():
            for start, end in _passages(_moments(part, staff), top):
                _write(start, "down", staff, before=True)
                _write(end, "stop", staff, before=False)


def _top_lines(part: ET.Element) -> dict[str, int]:
    found = {}
    for clef in part.iter("clef"):
        if (top := _TOP_LINE.get(clef.findtext("sign", ""))) is not None:
            found[clef.get("number", "1")] = top + 7 * int(clef.findtext("clef-octave-change") or 0)
    return found


def _moments(part: ET.Element, staff: str) -> list[tuple[int, ET.Element, list[ET.Element], int]]:
    """The notes of one staff that are struck together: their bar, where they stand in the file, and the lowest place."""
    found: list[tuple[int, ET.Element, list[ET.Element], int]] = []
    for bar, measure in enumerate(part.iter("measure")):
        voices = {note.findtext("voice") for note in measure.iter("note") if (note.findtext("staff") or "1") == staff}
        for note in measure.iter("note"):
            if (note.findtext("staff") or "1") != staff or note.find("pitch") is None:
                continue
            place = _place(note)
            if note.find("chord") is not None and found:
                *at, notes, lowest = found[-1]
                found[-1] = (*at, [*notes, note], min(lowest, place))
            else:
                # Two voices stand one after the other in the file, and a line over one of them would cover the other.
                found.append((bar, measure, [note], place if len(voices) == 1 else _BELOW_ALL))
    return found


def _place(note: ET.Element) -> int:
    return int(note.findtext("pitch/octave", "0")) * 7 + _STEPS.index(note.findtext("pitch/step", "C"))


def _passages(
    moments: list[tuple[int, ET.Element, list[ET.Element], int]], top: int
) -> Iterator[tuple[tuple[ET.Element, ET.Element], tuple[ET.Element, ET.Element]]]:
    """From the first to the last high note of each passage that is far above the staff for long enough."""
    runs: list[list[tuple[int, ET.Element, list[ET.Element], int]]] = [[]]
    for moment in moments:
        bar, lowest = moment[0], moment[3]
        if runs[-1] and (lowest < top + _STAYS or bar > runs[-1][-1][0] + 1):  # too low, or after a bar of rest
            runs.append([])
        if lowest >= top + (_STAYS if runs[-1] else _HIGH):
            runs[-1].append(moment)
    for run in runs:
        if sum(moment[3] >= top + _FAR for moment in run) < _MOMENTS:
            continue
        last = next(moment for moment in reversed(run) if moment[3] >= top + _HIGH)
        yield (run[0][1], run[0][2][0]), (last[1], last[2][-1])


def _write(at: tuple[ET.Element, ET.Element], kind: str, staff: str, *, before: bool) -> None:
    measure, note = at
    direction = ET.Element("direction", placement="above")
    ET.SubElement(ET.SubElement(direction, "direction-type"), "octave-shift", type=kind, size="8", number="1")
    ET.SubElement(direction, "staff").text = staff
    measure.insert(list(measure).index(note) + (0 if before else 1), direction)
