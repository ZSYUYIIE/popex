"""The eighths of a recording without drums that the musician says is in 6/8 or 12/8.

A tracker follows whatever pulse is near 115 a minute. In slow 6/8 those are the eighths, in faster 6/8 the quarters
or the dotted quarters. A bar of 6/8 may start on any eighth, so those are needed. The notes are therefore followed at
the tempo the tracker likes and at one and a half, two and three times it. The trees of :mod:`app.three_or_six` say
at which of them the song sounds most like six eighths in two groups; how many notes fall on the pulses, and
that eighths are seldom very slow or very fast, count a little too. See docs/free-bars.md.
"""

from __future__ import annotations

import math
import statistics
from typing import Any

import numpy as np

from app.bar_path import bar_start_odds
from app.beat_grid import beat_position, smooth_beats
from app.note_beats import Notes, beats_of_the_notes
from app.three_or_six import SIX_EIGHT, three_signs, way_chances

#: Faster pulses than these are not read as beats.
FASTEST_BPM = 300.0
_TIMES = (1.0, 1.5, 2.0, 3.0)
_USUAL_BPM, _SPREAD = 170.0, 0.7
_ON_PULSE, _ON_PULSE_COUNTS = 0.15, 6.0
_LEAST = 1e-6


def eighths_of_six_eight(notes: Notes) -> dict[str, Any] | None:
    """The timing whose beats are the eighths of 6/8, or ``None`` when the notes say too little."""
    tracked = beats_of_the_notes(notes)
    if tracked is None:
        return None
    tempo = 60.0 / statistics.median(b - a for a, b in zip(tracked["beatsSeconds"], tracked["beatsSeconds"][1:]))
    found = [tracked, *(beats_of_the_notes(notes, tempo * times) for times in _TIMES[1:] if tempo * times <= FASTEST_BPM)]
    fits = [(_fit(notes, timing["beatsSeconds"]), index) for index, timing in enumerate(found) if timing is not None]
    best, index = max(fits, key=lambda fit: (fit[0], -fit[1]))
    return found[index] if math.isfinite(best) else None


def _fit(notes: Notes, beats: list[float]) -> float:
    """How much the song sounds like 6/8 when these are its eighths, in log odds."""
    pulses = smooth_beats(beats)
    if pulses is None:
        return -math.inf
    count, step = len(pulses), statistics.median(b - a for a, b in zip(pulses, pulses[1:]))
    placed = [(beat_position(pulses, start), beat_position(pulses, end), midi, weight) for start, end, midi, weight in notes]
    placed = [note for note in placed if -0.5 < note[0] < count - 0.3]
    if not placed:
        return -math.inf
    ways, signs = three_signs(placed, count, step, bar_start_odds(placed, count))
    chances = way_chances(signs)
    chance = float(np.clip(max(chance for (kind, _first), chance in zip(ways, chances) if kind == SIX_EIGHT), _LEAST, 1 - _LEAST))
    on_pulse = sum(abs(note[0] - round(note[0])) < _ON_PULSE for note in placed) / len(placed)
    usual = math.log(60.0 / step / _USUAL_BPM) ** 2 / (2 * _SPREAD**2)
    return math.log(chance / (1 - chance)) + _ON_PULSE_COUNTS * on_pulse - usual


__all__ = ["FASTEST_BPM", "eighths_of_six_eight"]
