"""The bass under a chord, written after a slash where it is not the root: C/E, Am/G.

The chord itself is heard elsewhere (:mod:`app.audio_chords`). Its bass is read
from the bass line written in the same bar, so the symbol always agrees with the
notes below it. Only notes of the chord count: the third, the fifth and the
sevenths, and only where the bass starts on them and stays, so a
bass that plays root and fifth in turn changes nothing. See docs/audio-chords.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.score_construction import parse_chord_symbol
from app.short_bars import measure_beats

BASS_KINDS = frozenset({"bass", "mix_bass"})
_STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_NAMES = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
#: How much of the bass's time under the chord one note has to hold.
_HELD_SHARE = 0.6
#: How much of the chord the bass has to sound at all.
_HEARD_SHARE = 0.25
_TOLERANCE = 1e-6


def _bass_steps(symbol: str) -> tuple[int, frozenset[int]] | None:
    """The root of a chord and how far above it a bass may lie; ``None`` for a symbol that has a bass already."""
    parsed = parse_chord_symbol(symbol)
    if parsed is None or parsed["bassStep"] is not None:
        return None
    root = (_STEPS[parsed["rootStep"]] + parsed["rootAlter"]) % 12
    quality = parsed["kindText"]
    if quality == "dim":
        return root, frozenset({3})
    if quality == "5":
        return root, frozenset({7})
    minor = quality.startswith("m") and not quality.startswith("maj")
    return root, frozenset({3, 7, 10} if minor else {4, 7, 10, 11})


def _held(notes: Sequence[tuple[float, float, int]], start: float, end: float) -> tuple[int, float] | None:
    """The bass pitch class that starts the span and holds most of it, and its share; else ``None``."""
    time: dict[int, float] = {}
    first: tuple[float, int] | None = None
    for begins, ends, pitch in notes:
        overlap = min(ends, end) - max(begins, start)
        if overlap <= _TOLERANCE:
            continue
        time[pitch % 12] = time.get(pitch % 12, 0.0) + overlap
        if first is None or begins < first[0]:
            first = (begins, pitch % 12)
    total = sum(time.values())
    if first is None or total < _HEARD_SHARE * (end - start):
        return None
    pitch = max(time, key=lambda item: (time[item], item == first[1]))
    return (pitch, time[pitch] / total) if pitch == first[1] else None


def _with_bass(symbol: str, notes: Sequence[tuple[float, float, int]], start: float, end: float) -> str:
    chord, held = _bass_steps(symbol), _held(notes, start, end)
    if chord is None or held is None or held[1] < _HELD_SHARE or (held[0] - chord[0]) % 12 not in chord[1]:
        return symbol
    return f"{symbol}/{_NAMES[held[0]]}"


def name_basses(measures: Sequence[dict[str, Any]], beats_per_measure: int) -> int:
    """Add the bass to the chord symbols of the bars; returns how many symbols got one."""
    line = sorted(
        (float(note["quantizedBeat"]), float(note["quantizedEndBeat"]), int(note["midiNote"]))
        for measure in measures
        for note in measure["notes"]
        if note.get("sourceKind") in BASS_KINDS
    )
    named = waiting = 0
    for index, measure in enumerate(measures):
        beats = measure_beats(measure, beats_per_measure)
        # Every bar takes the same room, also a shorter one (app/short_bars.py).
        bar_start = float(index * beats_per_measure)
        bar_end = bar_start + beats
        while waiting < len(line) and line[waiting][1] <= bar_start + _TOLERANCE:
            waiting += 1
        notes = [
            (max(begins, bar_start) - bar_start, min(ends, bar_end) - bar_start, pitch)
            for begins, ends, pitch in _until(line, waiting, bar_end)
            if ends > bar_start + _TOLERANCE
        ]
        if notes and measure.get("chordSymbol") is not None:
            named += _name(measure, "chordSymbol", notes, 0.0, float(beats))
        elif notes and measure.get("chordChanges"):
            changes = measure["chordChanges"]
            ends = [float(change["beat"]) for change in changes[1:]] + [float(beats)]
            for change, end in zip(changes, ends):
                named += _name(change, "symbol", notes, float(change["beat"]), end)
    return named


def _name(
    holder: dict[str, Any], key: str, notes: Sequence[tuple[float, float, int]], start: float, end: float
) -> bool:
    before = holder[key]
    holder[key] = _with_bass(before, notes, start, end)
    return holder[key] != before


def _until(line: Sequence[tuple[float, float, int]], index: int, end: float) -> list[tuple[float, float, int]]:
    notes = []
    while index < len(line) and line[index][0] < end - _TOLERANCE:
        notes.append(line[index])
        index += 1
    return notes


__all__ = ["BASS_KINDS", "name_basses"]
