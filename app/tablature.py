"""Playable string and fret positions for already-transcribed pitched notes.

Tablature is a separate layer from pitch transcription: this module never
changes a note's pitch, timing, or identity. It only proposes where a note
could be played on a fretted instrument, so the suggestion stays editable.

Standard tunings (string 1 is the highest-sounding string, as in MusicXML):

======  ==========================  =====  ==================
Id      Strings 1..n (MIDI)         Frets  Max fretted span
======  ==========================  =====  ==================
guitar  E4 B3 G3 D3 A2 E2           21     4 frets
        (64 59 55 50 45 40)
bass    G2 D2 A1 E1 (43 38 33 28)   20     4 frets
======  ==========================  =====  ==================

Algorithm (deterministic Viterbi over onset groups):

- notes that start on the same quantized beat form one group (a chord);
- every playable position set for a group uses distinct strings and keeps
  the fretted notes within the span limit (open strings are always free);
- a group's own cost prefers low positions and compact shapes:
  ``0.1 * mean fret + 0.5 * span + 0.15 * frets above 12``;
- the fretting hand covers a window of ``max span + 1`` frets starting at
  fret ``w``; a shape fits every window that contains its fretted notes
  (open strings fit anywhere), and each window keeps its cheapest shape;
- moving the hand between groups costs ``1.0 + 0.6 * |window change|``
  (nothing when it stays put), plus ``0.05`` per string of average string
  movement, so notes inside one position cost nothing to reach;
- a leap of more than three frets costs more the less time there is for it,
  from ``0.6`` seconds between two groups down (``3 * (0.6 / seconds - 1)`` for
  every fret above three);
- a string still sounds while its note is held, so a later note on the same
  string at another fret cuts it short (the same fret only strikes it anew). That costs ``3`` for a note held at least ``0.5``
  seconds longer, less for one that would have ended soon after, and nothing
  within ``0.1`` seconds of its end, so a held note mostly keeps its string
  while the notes over or under it go on other strings;
- the highest or the lowest note of a group may be left without a position.
  That costs ``20`` where ``0.8`` seconds or more lie on both sides, which is
  more than nearly any leap, and down to ``8`` in a hurry, which is less than
  a hand that is sent up the neck and back within a beat. Such a note is
  ``unplayable`` here: it keeps its place on the staff;
- notes outside the instrument's range are ``out_of_range``; when a chord
  cannot be played at all, its least confident notes are marked
  ``unplayable`` one by one until the rest fit. Nothing is dropped,
  transposed, or re-voiced.

Limitations: no techniques; a held note may still be cut where its string is the only one that can play the next note.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.score_limits import MAX_SCORE_NOTES

TABLATURE_VERSION = "tab-fingering-v3"
TAB_STATUSES = frozenset({"assigned", "out_of_range", "unplayable"})
_MAX_CANDIDATES_PER_GROUP = 48
_MAX_COMBINATIONS = 4096
_MAX_TAB_NOTES = MAX_SCORE_NOTES


class TablatureError(RuntimeError):
    """Tablature positions could not be computed safely."""


@dataclass(frozen=True, slots=True)
class TabInstrument:
    id: str
    label: str
    strings: tuple[int, ...]  # open-string MIDI notes, string 1 first
    frets: int
    max_span: int
    tuning_name: str
    capo: int = 0  # fret of a capo; open strings and frets above already allow for it

    @property
    def lowest(self) -> int:
        return min(self.strings)

    @property
    def highest(self) -> int:
        return max(self.strings) + self.frets


TAB_INSTRUMENTS: dict[str, TabInstrument] = {
    "bass": TabInstrument(
        id="bass",
        label="Bass",
        strings=(43, 38, 33, 28),
        frets=20,
        max_span=4,
        tuning_name="Standard 4-string (E A D G)",
    ),
    "guitar": TabInstrument(
        id="guitar",
        label="Guitar",
        strings=(64, 59, 55, 50, 45, 40),
        frets=21,
        max_span=4,
        tuning_name="Standard 6-string (E A D G B E)",
    ),
}
TAB_INSTRUMENT_ORDER = ("bass", "guitar")

# Tunings a musician can choose per instrument: id -> (name, open strings, string 1 first).
# "standard" is always the instrument's entry in TAB_INSTRUMENTS.
TAB_TUNINGS: dict[str, dict[str, tuple[str, tuple[int, ...]]]] = {
    "bass": {
        "standard": ("Standard 4-string (E A D G)", (43, 38, 33, 28)),
        "five_string": ("5-string (B E A D G)", (43, 38, 33, 28, 23)),
        "drop_d": ("Drop D (D A D G)", (43, 38, 33, 26)),
        "half_step_down": ("Half step down (Eb Ab Db Gb)", (42, 37, 32, 27)),
        "whole_step_down": ("Whole step down (D G C F)", (41, 36, 31, 26)),
    },
    "guitar": {
        "standard": ("Standard 6-string (E A D G B E)", (64, 59, 55, 50, 45, 40)),
        "drop_d": ("Drop D (D A D G B E)", (64, 59, 55, 50, 45, 38)),
        "half_step_down": ("Half step down (Eb Ab Db Gb Bb Eb)", (63, 58, 54, 49, 44, 39)),
        "whole_step_down": ("Whole step down (D G C F A D)", (62, 57, 53, 48, 43, 38)),
        "dadgad": ("DADGAD (D A D G A D)", (62, 57, 55, 50, 45, 38)),
        "open_g": ("Open G (D G D G B D)", (62, 59, 55, 50, 43, 38)),
        "open_d": ("Open D (D A D F# A D)", (62, 57, 54, 50, 45, 38)),
        "open_e": ("Open E (E B E G# B E)", (64, 59, 56, 52, 47, 40)),
        "drop_c": ("Drop C (C G C F A D)", (62, 57, 53, 48, 43, 36)),
    },
}


# The highest capo fret a musician can choose; frets are then counted from the capo.
MAX_CAPO = 9
CAPO_INSTRUMENTS = frozenset({"guitar"})


def tuned_instrument(instrument_id: str, tuning_id: str = "standard", capo: int = 0) -> TabInstrument:
    """Return the instrument with the strings of one of its tunings.

    With a capo on fret ``capo`` every open string sounds that many semitones
    higher and frets are counted from the capo, as a player reads them.
    """
    base = TAB_INSTRUMENTS.get(instrument_id)
    tuning = TAB_TUNINGS.get(instrument_id, {}).get(tuning_id)
    if base is None or tuning is None:
        raise TablatureError("Unsupported tablature tuning.")
    if type(capo) is not int or not 0 <= capo <= MAX_CAPO or (capo and instrument_id not in CAPO_INSTRUMENTS):
        raise TablatureError("Unsupported capo position.")
    if tuning_id == "standard" and not capo:
        return base
    name, strings = tuning
    return TabInstrument(
        id=base.id,
        label=base.label,
        strings=tuple(open_note + capo for open_note in strings),
        frets=base.frets - capo,
        max_span=base.max_span,
        tuning_name=f"{name}, capo {capo}" if capo else name,
        capo=capo,
    )


def positions_for(midi_note: int, instrument: TabInstrument) -> list[tuple[int, int]]:
    """Return every ``(string, fret)`` that sounds ``midi_note``, string 1 first."""
    return [
        (index + 1, midi_note - open_note)
        for index, open_note in enumerate(instrument.strings)
        if 0 <= midi_note - open_note <= instrument.frets
    ]


_LEAP_SECONDS, _LEAP_FRETS, _HURRY = 0.6, 3, 3.0
_LEFT_OUT_COST, _LEFT_OUT_IN_A_HURRY, _ROOM_SECONDS = 20.0, 8.0, 0.8
#: What it costs to cut a held note short by playing on its string, and over how many seconds of it the cost grows.
_CUT_COST, _CUT_SECONDS, _CUT_GRACE_SECONDS = 3.0, 0.5, 0.1


@dataclass(frozen=True, slots=True)
class _Candidate:
    positions: tuple[tuple[int, int] | None, ...]  # aligned with the group's playable notes; None where one is left out
    cost: float
    mean_string: float | None  # None where nothing is played


def _shape_cost(positions: Sequence[tuple[int, int]], instrument: TabInstrument) -> float | None:
    frets = [fret for _string, fret in positions]
    fretted = [fret for fret in frets if fret > 0]
    span = max(fretted) - min(fretted) if fretted else 0
    if span > instrument.max_span:
        return None
    mean_fret = sum(frets) / len(frets)
    above_twelve = sum(max(0, fret - 12) for fret in frets)
    return 0.1 * mean_fret + 0.5 * span + 0.15 * above_twelve


def _group_candidates(
    midi_notes: Sequence[int], instrument: TabInstrument
) -> list[_Candidate]:
    options = [positions_for(note, instrument) for note in midi_notes]
    candidates: list[_Candidate] = []
    for count, combination in enumerate(itertools.product(*options)):
        if count >= _MAX_COMBINATIONS:
            break
        strings = [string for string, _fret in combination]
        if len(set(strings)) != len(strings):
            continue
        cost = _shape_cost(combination, instrument)
        if cost is None:
            continue
        candidates.append(
            _Candidate(
                positions=tuple(combination),
                cost=cost,
                mean_string=sum(strings) / len(strings),
            )
        )
    candidates.sort(key=lambda item: (item.cost, item.positions))
    return candidates[:_MAX_CANDIDATES_PER_GROUP]


def _string_cost(before: _Candidate, after: _Candidate) -> float:
    if before.mean_string is None or after.mean_string is None:
        return 0.0
    return 0.05 * abs(before.mean_string - after.mean_string)


def _cut_cost(sounding: Mapping[int, tuple[float, int]], shape: _Candidate, start: float) -> float:
    """What it costs that ``shape``, played at ``start`` seconds, stops notes that still sound on its strings.

    ``sounding`` maps a string to the second at which the note last played on it ends, and its fret. Playing
    the same fret again only strikes the note anew.
    """
    total = 0.0
    for place in shape.positions:
        if place is None or place[0] not in sounding:
            continue
        end, fret = sounding[place[0]]
        left = end - start
        if fret != place[1] and left > _CUT_GRACE_SECONDS:
            total += _CUT_COST * min(1.0, left / _CUT_SECONDS)
    return total


def _still_sounding(
    before: Mapping[int, tuple[float, int]], shape: _Candidate, start: float, ends: Sequence[float | None]
) -> dict[int, tuple[float, int]]:
    """The strings that sound after a group is played at ``start``, with their ends and frets: its own, and the
    earlier ones still held."""
    sounding = {string: held for string, held in before.items() if held[0] > start}
    for place, end in zip(shape.positions, ends):
        if place is not None:
            sounding[place[0]] = (end if end is not None else start, place[1])
    return sounding


def _end_seconds(note: Mapping[str, Any], seconds_per_beat: float) -> float | None:
    end = note.get("quantizedEndBeat")
    if isinstance(end, bool) or not isinstance(end, (int, float)) or not math.isfinite(float(end)):
        return None
    return float(end) * seconds_per_beat


def _with_one_left_out(midi_notes: Sequence[int], instrument: TabInstrument, room: float) -> list[_Candidate]:
    """The shapes of a group without its highest or its lowest note, from cheap to dear.

    ``room`` is the time in seconds to the nearest other group.
    """
    cost = _LEFT_OUT_IN_A_HURRY + (_LEFT_OUT_COST - _LEFT_OUT_IN_A_HURRY) * min(1.0, room / _ROOM_SECONDS)
    if len(midi_notes) == 1:
        return [_Candidate(positions=(None,), cost=cost, mean_string=None)]
    without_highest = [
        _Candidate((*shape.positions, None), shape.cost + cost, shape.mean_string)
        for shape in _group_candidates(midi_notes[:-1], instrument)
    ]
    without_lowest = [
        _Candidate((None, *shape.positions), shape.cost + cost, shape.mean_string)
        for shape in _group_candidates(midi_notes[1:], instrument)
    ]
    return sorted([*without_highest, *without_lowest], key=lambda shape: shape.cost)


def assign_tablature(
    notes: Sequence[Mapping[str, Any]],
    instrument_id: str | TabInstrument,
    *,
    seconds_per_beat: float = 0.5,
) -> dict[str, dict[str, Any]]:
    """Return ``{note id: {status, string, fret}}`` for one instrument.

    ``instrument_id`` is a standard-tuned instrument id or a tuned instrument.
    Each note needs ``id``, ``midiNote``, ``quantizedBeat`` and ``confidence``; a
    ``quantizedEndBeat`` says how long it is held, so later notes keep off its string.
    ``seconds_per_beat`` says how much time the hand has between two of them.
    """
    instrument = (
        instrument_id if isinstance(instrument_id, TabInstrument) else TAB_INSTRUMENTS.get(instrument_id)
    )
    if instrument is None:
        raise TablatureError("Unsupported tablature instrument.")
    if len(notes) > _MAX_TAB_NOTES:
        raise TablatureError("Too many notes for tablature.")
    result: dict[str, dict[str, Any]] = {}
    groups: dict[float, list[Mapping[str, Any]]] = {}
    for note in notes:
        note_id = note.get("id")
        midi = note.get("midiNote")
        beat = note.get("quantizedBeat")
        confidence = note.get("confidence")
        if (
            not isinstance(note_id, str)
            or note_id in result
            or isinstance(midi, bool)
            or not isinstance(midi, int)
            or isinstance(beat, bool)
            or not isinstance(beat, (int, float))
            or not math.isfinite(float(beat))
            or isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
        ):
            raise TablatureError("A tablature note is malformed.")
        if positions_for(midi, instrument):
            groups.setdefault(float(beat), []).append(note)
            result[note_id] = {"status": "assigned", "string": None, "fret": None}
        else:
            result[note_id] = {"status": "out_of_range", "string": None, "fret": None}

    chain: list[tuple[list[Mapping[str, Any]], list[_Candidate]]] = []
    seconds: list[float] = []
    for beat in sorted(groups):
        playable = sorted(
            groups[beat], key=lambda item: (-float(item["confidence"]), item["midiNote"], item["id"])
        )
        candidates: list[_Candidate] = []
        while playable:
            if len(playable) <= len(instrument.strings):
                ordered = sorted(playable, key=lambda item: (item["midiNote"], item["id"]))
                candidates = _group_candidates([item["midiNote"] for item in ordered], instrument)
                if candidates:
                    playable = ordered
                    break
            dropped = playable.pop()  # least confident note gives way first
            result[dropped["id"]]["status"] = "unplayable"
        if candidates:
            chain.append((playable, candidates))
            seconds.append(beat * seconds_per_beat)

    if not chain:
        return result
    for index, (group_notes, candidates) in enumerate(chain):
        gaps = [abs(seconds[index] - seconds[other]) for other in (index - 1, index + 1) if 0 <= other < len(chain)]
        pitches = [item["midiNote"] for item in group_notes]
        candidates.extend(_with_one_left_out(pitches, instrument, min(gaps, default=math.inf)))
    windows = range(1, instrument.frets + 1)

    def by_window(candidates: list[_Candidate]) -> dict[int, _Candidate]:
        best_shape: dict[int, _Candidate] = {}
        for candidate in candidates:  # already sorted cheapest first, the ones that leave a note out last
            fretted = [place[1] for place in candidate.positions if place is not None and place[1] > 0]
            low = max(fretted) - instrument.max_span if fretted else 1
            high = min(fretted) if fretted else instrument.frets
            for window in range(max(1, low), high + 1):
                best_shape.setdefault(window, candidate)
        return best_shape

    shapes = [by_window(candidates) for _notes, candidates in chain]
    ends = [[_end_seconds(note, seconds_per_beat) for note in group_notes] for group_notes, _candidates in chain]
    best = {window: shape.cost for window, shape in shapes[0].items()}
    back: list[dict[int, int]] = [{}]
    # Along the best way to each window: the strings that still sound, and until when.
    sounding = {window: _still_sounding({}, shape, seconds[0], ends[0]) for window, shape in shapes[0].items()}
    for index in range(1, len(chain)):
        hurry = max(0.0, _LEAP_SECONDS / max(0.05, seconds[index] - seconds[index - 1]) - 1.0)
        row: dict[int, float] = {}
        row_back: dict[int, int] = {}
        for window, shape in shapes[index].items():
            total, origin = min(
                (
                    cost
                    + (1.0 + 0.6 * abs(window - prior) if window != prior else 0.0)
                    + _HURRY * hurry * max(0, abs(window - prior) - _LEAP_FRETS)
                    + _string_cost(shapes[index - 1][prior], shape)
                    + _cut_cost(sounding[prior], shape, seconds[index]),
                    prior,
                )
                for prior, cost in best.items()
            )
            row[window] = total + shape.cost
            row_back[window] = origin
        best = row
        back.append(row_back)
        sounding = {
            window: _still_sounding(sounding[row_back[window]], shape, seconds[index], ends[index])
            for window, shape in shapes[index].items()
        }
    window = min(best, key=lambda key: (best[key], key))
    for index in range(len(chain) - 1, -1, -1):
        group_notes, _candidates = chain[index]
        shape = shapes[index][window]
        for note, place in zip(group_notes, shape.positions):
            result[note["id"]] = (
                {"status": "unplayable", "string": None, "fret": None}
                if place is None
                else {"status": "assigned", "string": place[0], "fret": place[1]}
            )
        if index:
            window = back[index][window]
    return result


def tab_position_is_consistent(
    midi_note: int,
    instrument_id: str,
    string: int,
    fret: int,
    instruments: Mapping[str, TabInstrument] | None = None,
) -> bool:
    """Return whether ``string``/``fret`` sounds exactly ``midi_note``.

    ``instruments`` maps instrument ids to the score's tuned instruments;
    without it the standard tunings apply.
    """
    instrument = (instruments or TAB_INSTRUMENTS).get(instrument_id)
    if instrument is None or not 1 <= string <= len(instrument.strings):
        return False
    return 0 <= fret <= instrument.frets and instrument.strings[string - 1] + fret == midi_note


__all__ = [
    "TABLATURE_VERSION",
    "TAB_INSTRUMENTS",
    "TAB_INSTRUMENT_ORDER",
    "TAB_STATUSES",
    "TAB_TUNINGS",
    "CAPO_INSTRUMENTS",
    "MAX_CAPO",
    "TabInstrument",
    "TablatureError",
    "assign_tablature",
    "positions_for",
    "tab_position_is_consistent",
    "tuned_instrument",
]
