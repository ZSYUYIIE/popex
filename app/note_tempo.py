"""The tempo of music without drums, by how the notes divide the beat.

A tracker that follows a plucked pattern easily settles on two thirds or four thirds of the real tempo, because
accents come back at that distance as well. The notes give it away: at the real tempo they start on the beat, the
half or the quarter of it. At a wrong one they start anywhere, or on thirds while bars of four fit much better at
another tempo. Songs whose beat is really divided in three have bars of three there, so they keep their tempo.

See docs/beat-grid.md for what was measured.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from app.bar_path import bars_fit
from app.beat_grid import beat_position, smooth_beats
from app.note_beats import Notes, beats_of_the_notes

#: The tempos tried, from half to twice the one tracked. A tracker settles on the nearest that it can follow.
_TIMES = tuple(2 ** (step / 12) for step in range(-12, 13) if step)
_SLOWEST_BPM, _FASTEST_BPM = 45.0, 240.0
#: How evenly notes lie on halves or quarters of the beat, from 0 (anywhere) to 1 (exactly): a tempo below the first
#: is in doubt, and another has to reach the second and lead by the third.
_DOUBTED, _EVEN, _EVEN_LEAD = 0.3, 0.45, 0.25
#: On thirds so clearly, the beat may be divided in three.
_IN_THREES = 0.4
#: The bars, in evidence per usual bar (:mod:`app.bar_path`): they may fit a little worse at the new tempo, but
#: have to fit better by this much, and count four, where the beat may be divided in three.
_WORSE_BARS, _BETTER_BARS, _FOUR = 0.5, 0.5, 4


def beats_that_notes_divide(notes: Notes, tracked: dict[str, Any]) -> dict[str, Any]:
    """The timing followed on these notes, at another tempo if they divide only its beats evenly."""
    now = _judged(notes, tracked["beatsSeconds"])
    if now is None or now[0] >= _DOUBTED:
        return tracked
    _even, thirds, bars, _per_bar = now
    found, most = tracked, -np.inf
    usual = 60.0 / float(np.median(np.diff(tracked["beatsSeconds"])))
    for times in _TIMES:
        tempo = usual * times
        timing = beats_of_the_notes(notes, tempo) if _SLOWEST_BPM <= tempo <= _FASTEST_BPM else None
        judged = None if timing is None else _judged(notes, timing["beatsSeconds"])
        if judged is None or judged[0] < max(_EVEN, now[0] + _EVEN_LEAD) or judged[2] <= bars - _WORSE_BARS:
            continue
        if thirds >= _IN_THREES and (judged[3] != _FOUR or judged[2] <= bars + _BETTER_BARS):
            continue
        if judged[2] > most:
            found, most = timing, judged[2]
    return found


def _judged(notes: Notes, beats: Sequence[float]) -> tuple[float, float, float, int] | None:
    """How evenly the notes lie on halves and quarters and on thirds of these beats, and the bars that fit best."""
    pulses = smooth_beats(beats)
    if pulses is None:
        return None
    placed = [(beat_position(pulses, start), beat_position(pulses, end), midi, weight) for start, end, midi, weight in notes]
    bars = bars_fit(placed, pulses)
    if bars is None:
        return None
    starts = np.array([note[0] for note in placed])
    halves, thirds, quarters = (float(abs(np.mean(np.exp(2j * np.pi * parts * starts)))) for parts in (2, 3, 4))
    return max(halves, quarters), thirds, *bars


__all__ = ["beats_that_notes_divide"]
