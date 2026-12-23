"""Where the bars of a song in 4/4 start, and single bars of two beats among them.

Songs often put half a bar before a chorus. Counted in fours, every bar after
it starts on beat 3. The harmony, the bass and the held notes show it: up to
some place they speak for one set of bar lines, and after it for the set two
beats later. The bars are the likeliest path through the beats, four beats at
a time; now and then a bar may have two, at a price high enough that songs
without one keep their bars.

The same evidence, summed over the whole song, says which beat starts the bars
when the drums and chord changes leave it open.

The signs of a bar start and the trees that weigh them are those of
:mod:`app.bar_path`. See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import math

import numpy as np

from app.bar_path import bar_start_odds

_BAR = 4
_HALF = 2
# What a bar of two beats costs against the evidence for the bar lines after it, in log odds.
_HALF_BAR_COST = 11.0
_MIN_BARS = 16
_MIN_NOTES = 40
# This close to the start or the end, too little music speaks for the other bar lines.
_EDGE_BARS = 3


@dataclass(frozen=True, slots=True)
class BarsOfFour:
    """Which beats start a bar, as indexes of beats."""

    first_beat: int  # a beat that starts a bar before any bar of two
    half_bars: tuple[int, ...]  # the beats that start a bar of two
    chance: float  # how much the beats that start bars look like it, on average
    odds: tuple[float, ...]  # for each of the first four beats, how much every fourth beat from it does


def find_bars_of_four(
    notes: Sequence[tuple[float, float, int, float]], beats: int, *, bar_line: int | None = None
) -> BarsOfFour | None:
    """The likeliest bars in ``beats`` beats of music in 4/4, or ``None`` with too little to go by.

    ``notes`` are ``(start, end, midi, weight)`` in beats. ``bar_line`` is a beat
    that the musician made the start of a bar. All bars then move later with
    it, the bars of two among them; it never makes a new one.
    """
    heard = [note for note in notes if -0.5 < note[0] < beats - 0.3]
    if beats < _MIN_BARS * _BAR or len(heard) < _MIN_NOTES:
        return None
    odds = bar_start_odds(heard, beats)
    path = _likeliest(odds)
    edge = _EDGE_BARS * _BAR
    half_bars = [
        beat for beat, following in zip(path, path[1:])
        if following - beat == _HALF and edge <= beat <= beats - edge
    ]
    every_fourth = [float(odds[beat::_BAR].mean()) for beat in range(_BAR)]
    if not half_bars:
        first = every_fourth.index(max(every_fourth))
        path = list(range(first, beats, _BAR))
    chance = float(np.mean(1.0 / (1.0 + np.exp(-odds[path]))))
    if bar_line is not None and bar_line >= path[0]:
        later = bar_line - max(beat for beat in path if beat <= bar_line)
        path = [beat + later for beat in path]
        half_bars = [beat + later for beat in half_bars]
    return BarsOfFour(first_beat=path[0], half_bars=tuple(half_bars), chance=round(chance, 3), odds=tuple(every_fourth))


def _likeliest(odds: np.ndarray) -> list[int]:
    """The chain of bar starts with the most evidence, from the first bar to the last."""
    beats = len(odds)
    best = np.full(beats, -math.inf)
    before = np.full(beats, -1)
    for beat in range(beats):
        if beat < _BAR:
            best[beat] = odds[beat]
        for step, cost in ((_BAR, 0.0), (_HALF, _HALF_BAR_COST)):
            if beat >= step and best[beat - step] - cost + odds[beat] > best[beat]:
                best[beat] = best[beat - step] - cost + odds[beat]
                before[beat] = beat - step
    last = max(range(beats - _BAR, beats), key=lambda beat: best[beat])
    chain = [last]
    while before[chain[-1]] >= 0:
        chain.append(int(before[chain[-1]]))
    return chain[::-1]


__all__ = ["BarsOfFour", "find_bars_of_four"]
