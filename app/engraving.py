"""Write the rhythm of a finished MusicXML score the way printed music does.

The score builder places notes and leaves invisible spacers between them. This
pass turns that into notation a player can count:

- gaps in the main voice of a staff become rests that show the beats, and a bar
  with nothing written gets a whole-bar rest;
- a length no single note can show, or one that hides the beat, is written as
  tied notes;
- every note gets its written value and dots;
- a drum hit lasts until the next hit or beat, since it has no length of its own;
- eighths and shorter are beamed by beat.

Sounding times never change. A rest means that nothing is written there, not
that the recording is proven silent.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
import copy
import xml.etree.ElementTree as ET

# (ticks as a share of a quarter note, written type, dots), longest first.
_VALUES: tuple[tuple[float, str, int], ...] = (
    (6.0, "whole", 1),
    (4.0, "whole", 0),
    (3.0, "half", 1),
    (2.0, "half", 0),
    (1.5, "quarter", 1),
    (1.0, "quarter", 0),
    (0.75, "eighth", 1),
    (0.5, "eighth", 0),
    (0.375, "16th", 1),
    (0.25, "16th", 0),
    (0.1875, "32nd", 1),
    (0.125, "32nd", 0),
    (0.0625, "64th", 0),
)
_BEAMS = {"eighth": 1, "16th": 2, "32nd": 3, "64th": 4}
# Children of <note> that must follow the written type, in schema order.
_AFTER_TYPE = ("accidental", "time-modification", "stem", "notehead", "staff", "beam", "notations", "lyric")
_AFTER_BEAM = ("notations", "lyric")


def engrave_rhythm(
    root: ET.Element,
    *,
    divisions: int,
    meter: int,
    compound: bool,
    short: Mapping[int, float] | None = None,
) -> None:
    """Rewrite every measure of ``root`` in place. ``meter`` is in quarter notes.

    ``short`` gives the bars that have fewer: bar index to quarter notes.
    """
    for part in root.iter("part"):
        silent = _tab_staves(part)
        staves = 1
        own = _own_voices(part)
        for index, measure in enumerate(part.findall("measure")):
            declared = measure.findtext("attributes/staves")
            if declared:
                staves = int(declared)
            beats = (short or {}).get(index, meter)
            _engrave_measure(measure, divisions, int(beats * divisions), beats, compound, staves, silent, own)


def engrave_accidentals(root: ET.Element, keys: Sequence[Mapping[str, int]]) -> None:
    """Write a sharp, flat or natural where a reader needs one.

    A sign holds to the end of its bar for the same step and octave, so it is
    not repeated, and a note that returns to another alteration in the bar gets
    its own sign. A note tied over the bar line needs none. ``keys`` maps steps
    to the alterations of the key signature, for every bar.
    """
    for part in root.iter("part"):
        silent = _tab_staves(part)
        for measure, key in zip(part.findall("measure"), keys):
            sounding: dict[tuple[int, str, str], int] = {}
            held: dict[tuple[int, str, str], int] = {}
            for note in _notes_in_time(measure):
                old = note.find("accidental")
                if old is not None:
                    note.remove(old)
                staff = int(note.findtext("staff") or 1)
                if note.find("pitch") is None or staff in silent:
                    continue
                step, alter = note.findtext("pitch/step") or "", int(note.findtext("pitch/alter") or 0)
                place = (staff, step, note.findtext("pitch/octave") or "")
                if place not in sounding and any(tie.get("type") == "stop" for tie in note.findall("tie")):
                    held[place] = alter
                    continue
                # A plain note after one held over the bar line gets a reminder.
                expected = sounding.get(place, held.get(place, key.get(step, 0)))
                if alter != expected or (place in held and place not in sounding and alter != key.get(step, 0)):
                    sign = ET.Element("accidental")
                    sign.text = {1: "sharp", -1: "flat", 0: "natural"}[alter]
                    _insert_before(note, [sign], _AFTER_TYPE[1:])
                sounding[place] = alter


def _notes_in_time(measure: ET.Element) -> list[ET.Element]:
    """The notes of a bar over all its voices, in the order they sound."""
    placed: list[tuple[int, int, ET.Element]] = []
    position = start = 0
    for child in measure:
        length = int(child.findtext("duration") or 0)
        if child.tag == "backup":
            position -= length
        elif child.tag == "forward":
            position += length
        elif child.tag == "note":
            if child.find("chord") is None:
                start, position = position, position + length
            placed.append((start, len(placed), child))
    return [note for _start, _order, note in sorted(placed, key=lambda item: item[:2])]


def _tab_staves(part: ET.Element) -> set[int]:
    """TAB staves repeat the staff above them, so they need no rests or beams of their own."""
    return {
        int(clef.get("number", "1")) for clef in part.iter("clef") if clef.findtext("sign") == "TAB"
    }


def _own_voices(part: ET.Element) -> dict[int, str]:
    """The first voice of every staff that has notes.

    A bar in which the staff is silent gets its rest in the same voice. In a voice of its own, a silent first bar
    would look like the main voice, and all notes after it like a second one with its stems down.
    """
    voices: dict[int, int] = {}
    for note in part.iter("note"):
        staff, voice = int(note.findtext("staff") or 1), int(note.findtext("voice") or 1)
        voices[staff] = min(voice, voices.get(staff, voice))
    return {staff: str(voice) for staff, voice in voices.items()}


def _engrave_measure(
    measure: ET.Element,
    divisions: int,
    bar: int,
    meter: float,
    compound: bool,
    staves: int,
    silent: set[int],
    own: Mapping[int, str],
) -> None:
    # Split the bar into its voices: runs of notes, spacers and marks between backups.
    head: list[ET.Element] = []
    voices: list[list[ET.Element]] = [[]]
    for child in list(measure):
        measure.remove(child)
        if child.tag == "backup":
            voices.append([])
        elif child.tag in ("attributes", "print", "barline"):
            head.append(child)
        else:
            voices[-1].append(child)
    for child in head:
        measure.append(child)
    rested: set[int] = set()
    written = 0
    for items in voices:
        staff = next((int(item.findtext("staff") or 1) for item in items if item.tag == "note"), None)
        if staff is None and written:
            continue  # nothing sounds in this voice and another one fills the bar
        lead = (staff or 1) not in rested and (staff or 1) not in silent
        rested.add(staff or 1)
        voice = next((item.findtext("voice") for item in items if item.tag == "note"), None) or "1"
        if written:
            _backup(measure, bar)
        written += 1
        beamed = (staff or 1) not in silent
        _write_voice(measure, items, divisions, bar, meter, compound, lead, beamed, voice, staff or 1, staves)
    for staff in range(1, staves + 1):
        if staff not in rested and staff not in silent:
            _backup(measure, bar)
            measure.append(_rest(bar, own.get(staff, str(100 + staff)), staff, staves, whole_bar=True))


def _write_voice(
    measure: ET.Element,
    items: list[ET.Element],
    divisions: int,
    bar: int,
    meter: float,
    compound: bool,
    lead: bool,
    beamed: bool,
    voice: str,
    staff: int,
    staves: int,
) -> None:
    beat = divisions * 3 // 2 if compound else divisions
    # A chord symbol or text inside the bar needs a rest that starts where it belongs.
    marks = sorted({int(item.findtext("offset") or 0) for item in items if item.tag in ("harmony", "direction")} - {0})
    if lead and not marks and not any(item.tag == "note" for item in items):
        for item in items:
            if item.tag != "forward":
                measure.append(item)
        measure.append(_rest(bar, voice, staff, staves, whole_bar=True))
        return
    position = 0
    written: list[tuple[int, int, ET.Element]] = []  # start, end, note

    def rests(start: int, end: int) -> None:
        inside = [mark for mark in marks if start < mark < end]
        if inside:
            for first, last in zip([start, *inside], [*inside, end]):
                rests(first, last)
            return
        values = _rest_values(start, end, divisions, beat, meter, compound)
        if any(_written_value(value, divisions) is None for value in values):
            # Next to a triplet length outside its group: no rest can show it.
            ET.SubElement(ET.SubElement(measure, "forward"), "duration").text = str(end - start)
            return
        for value in values:
            rest = _rest(value, voice, staff, staves)
            _set_type(rest, value, divisions)
            measure.append(rest)

    index = 0
    while index < len(items):
        item = items[index]
        index += 1
        if item.tag == "forward":
            length = int(item.findtext("duration") or 0)
            if not length:
                continue
            if lead:
                rests(position, position + length)
            else:
                measure.append(item)
            position += length
            continue
        if item.tag != "note":
            measure.append(item)
            continue
        chord = [item]
        while index < len(items) and items[index].tag == "note" and items[index].find("chord") is not None:
            chord.append(items[index])
            index += 1
        length = int(item.findtext("duration") or 0)
        ratio = item.find("time-modification")
        if ratio is not None:
            actual = int(ratio.findtext("actual-notes") or 1)
            normal = int(ratio.findtext("normal-notes") or 1)
            for note in chord:
                _set_type(note, length * actual // normal, divisions)
                measure.append(note)
            if item.find("rest") is None:
                written.append((position, position + length, item))
            position += length
            continue
        if item.find("unpitched") is not None and index < len(items) and items[index].tag == "forward":
            length += _let_ring(items[index], position + length, beat)
            for note in chord:
                note.find("duration").text = str(length)
        start = position
        pieces = _note_values(start, length, divisions, beat, meter, compound)
        for number, value in enumerate(pieces):
            if number and item.find("unpitched") is not None:
                # A tie would read as a second stroke: the hit has simply ended.
                if lead:
                    rests(position, position + value)
                else:
                    ET.SubElement(ET.SubElement(measure, "forward"), "duration").text = str(value)
                position += value
                continue
            for note in chord:
                piece = note if len(pieces) == 1 else _tied_piece(note, value, number, len(pieces))
                _set_type(piece, value, divisions)
                measure.append(piece)
                if note is item and note.find("rest") is None:
                    written.append((position, position + value, piece))
            position += value
    if lead and position < bar:
        rests(position, bar)
    if beamed:
        _beam(written, divisions, beat, meter, compound)


def _let_ring(spacer: ET.Element, end: int, beat: int) -> int:
    """Take up to the next beat from the space after a drum hit: a hit has no length of its own."""
    duration = spacer.find("duration")
    room = int(duration.text or 0)
    taken = min(room, -end % beat)
    duration.text = str(room - taken)
    return taken


def _rest_values(
    start: int, end: int, divisions: int, beat: int, meter: int, compound: bool
) -> list[int]:
    """Split a gap into rests that keep the beats visible."""
    values = []
    position = start
    while position < end:
        room = end - position
        if compound:
            into = position % beat
            choices = [beat] if into == 0 else []
            choices += [divisions] if into == 0 else []
        else:
            into = position % divisions
            choices = [divisions * 2] if meter == 4 and position % (divisions * 2) == 0 else []
            choices += [divisions] if into == 0 else []
        choices += [
            value
            for value in (divisions // 2, divisions // 4, divisions // 8)
            if into % value == 0 and into + value <= beat
        ]
        value = next((value for value in choices if value <= room), room)
        values.append(value)
        position += value
    return values


def _note_values(
    start: int, length: int, divisions: int, beat: int, meter: int, compound: bool
) -> list[int]:
    """Split a note into tied values that a single note can show without hiding the beat."""
    values: list[int] = []
    position, end = start, start + length
    while position < end:
        room = end - position
        into = position % beat
        if _reads_alone(position, room, divisions, beat, meter, compound):
            values.append(room)
            break
        # Up to the next beat, or as many whole beats as one note can show.
        if fine := _past_a_sixteenth(into, divisions):
            value = min(room, divisions // 4 - fine)
        elif into:
            value = min(room, beat - into)
        else:
            beats = room // beat
            value = room if beats == 0 else beats * beat
            while beats > 1 and not _reads_alone(position, value, divisions, beat, meter, compound):
                beats -= 1
                value = beats * beat
        if _written_value(value, divisions) is None:
            smaller = [
                int(share * divisions)
                for share, _type, _dots in _VALUES
                if int(share * divisions) == share * divisions and share * divisions < value
            ]
            if not smaller:
                values.append(room)
                break
            value = smaller[0]
        values.append(value)
        position += value
    if any(_written_value(value, divisions) is None for value in values):
        return [length]  # a triplet length outside its group: leave it whole
    return values


def _reads_alone(position: int, length: int, divisions: int, beat: int, meter: int, compound: bool) -> bool:
    if _written_value(length, divisions) is None:
        return False
    into = position % beat
    if fine := _past_a_sixteenth(into, divisions):
        return fine + length <= divisions // 4  # a longer one would hide where the sixteenths are
    if into + length <= beat:
        return True  # inside one beat
    if compound:
        return into == 0 and length % beat == 0
    if into == 0:
        # From a beat: whole beats, or a dotted quarter.
        return length % divisions == 0 or length == divisions * 3 // 2
    # The syncopations every player knows: an off-beat quarter that does not
    # hide the middle of a bar of four.
    crosses_middle = meter == 4 and position < 2 * divisions < position + length
    return into == divisions // 2 and length == divisions and not crosses_middle


def _past_a_sixteenth(into: int, divisions: int) -> int:
    """How far a place on a thirty-second lies behind its sixteenth; 0 for all other places."""
    behind = into % (divisions // 4)
    return behind if behind == divisions // 8 else 0


def _written_value(length: int, divisions: int) -> tuple[str, int] | None:
    return next(((name, dots) for share, name, dots in _VALUES if share * divisions == length), None)


def _set_type(note: ET.Element, length: int, divisions: int) -> None:
    written = _written_value(length, divisions)
    old = note.find("type")
    if old is not None:
        note.remove(old)
    for dot in note.findall("dot"):
        note.remove(dot)
    if written is None or note.find("rest[@measure]") is not None:
        return
    name, dots = written
    elements = [ET.Element("type")] + [ET.Element("dot") for _ in range(dots)]
    elements[0].text = name
    _insert_before(note, elements, _AFTER_TYPE)


def _insert_before(note: ET.Element, elements: Iterable[ET.Element], followers: tuple[str, ...]) -> None:
    place = next((index for index, child in enumerate(note) if child.tag in followers), len(note))
    for offset, element in enumerate(elements):
        note.insert(place + offset, element)


def _tied_piece(note: ET.Element, value: int, number: int, count: int) -> ET.Element:
    """One tied part of a note; accidentals belong to the first part only."""
    piece = copy.deepcopy(note)
    duration = piece.find("duration")
    assert duration is not None
    duration.text = str(value)
    if piece.find("unpitched") is not None:
        return piece
    stops = number > 0 or note.find("tie[@type='stop']") is not None
    starts = number < count - 1 or note.find("tie[@type='start']") is not None
    for tie in piece.findall("tie"):
        piece.remove(tie)
    notations = piece.find("notations")
    if notations is None:
        notations = ET.SubElement(piece, "notations")
    for tied in notations.findall("tied"):
        notations.remove(tied)
    kinds = (["stop"] if stops else []) + (["start"] if starts else [])
    after_duration = list(piece).index(duration) + 1
    for offset, kind in enumerate(kinds):
        piece.insert(after_duration + offset, ET.Element("tie", type=kind))
        notations.insert(offset, ET.Element("tied", type=kind))
    if number:
        accidental = piece.find("accidental")
        if accidental is not None:
            piece.remove(accidental)
    return piece


def _rest(length: int, voice: str, staff: int, staves: int, *, whole_bar: bool = False) -> ET.Element:
    note = ET.Element("note")
    ET.SubElement(note, "rest", {"measure": "yes"} if whole_bar else {})
    ET.SubElement(note, "duration").text = str(length)
    ET.SubElement(note, "voice").text = voice
    if staves > 1:
        ET.SubElement(note, "staff").text = str(staff)
    return note


def _backup(measure: ET.Element, length: int) -> None:
    ET.SubElement(ET.SubElement(measure, "backup"), "duration").text = str(length)


def _beam(
    notes: list[tuple[int, int, ET.Element]], divisions: int, beat: int, meter: int, compound: bool
) -> None:
    groups: list[list[tuple[int, int, ET.Element]]] = []
    for start, end, note in notes:
        levels = _BEAMS.get(note.findtext("type") or "", 0)
        if not levels or start // beat != (end - 1) // beat:
            groups.append([])
            continue
        previous = groups[-1] if groups else []
        joins = bool(previous) and previous[-1][1] == start and previous[-1][0] // beat == start // beat
        if joins:
            previous.append((start, end, note))
        else:
            groups.append([(start, end, note)])
    if meter == 4 and not compound:
        groups = _join_halves(groups, divisions)
    for group in groups:
        if len(group) < 2:
            continue
        levels = [_BEAMS[note.findtext("type") or ""] for _start, _end, note in group]
        for index, (_start, _end, note) in enumerate(group):
            beams = []
            for level in range(1, levels[index] + 1):
                before = index > 0 and levels[index - 1] >= level
                after = index + 1 < len(group) and levels[index + 1] >= level
                kind = (
                    "continue" if before and after
                    else "end" if before
                    else "begin" if after
                    else "backward hook" if index else "forward hook"
                )
                beam = ET.Element("beam", number=str(level))
                beam.text = kind
                beams.append(beam)
            _insert_before(note, beams, _AFTER_BEAM)


def _join_halves(
    groups: list[list[tuple[int, int, ET.Element]]], divisions: int
) -> list[list[tuple[int, int, ET.Element]]]:
    """Beam four plain eighths in one half of a 4/4 bar together, as printed music does."""

    def two_eighths(group: list[tuple[int, int, ET.Element]]) -> bool:
        return len(group) == 2 and all(end - start == divisions // 2 for start, end, _note in group)

    joined: list[list[tuple[int, int, ET.Element]]] = []
    for group in groups:
        if (
            joined
            and two_eighths(group)
            and two_eighths(joined[-1])
            and joined[-1][-1][1] == group[0][0]
            and group[0][0] % (2 * divisions) == divisions
        ):
            joined[-1] = joined[-1] + group
        else:
            joined.append(group)
    return joined


__all__ = ["engrave_rhythm"]
