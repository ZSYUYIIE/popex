"""Where the bars of a song in 4/4 start, and single shorter bars among them.

Songs often put half a bar before a chorus. Counted in fours, every bar after
it starts on beat 3. The harmony, the bass and the held notes show it: up to
some place they speak for one set of bar lines, and after it for the set two
beats later. The bars are the likeliest path through the beats, four beats at
a time; now and then a bar may have two, at a price high enough that songs
without one keep their bars.

Where drums and bass speak too, a bar may also have three beats, or a single beat may follow it: a singer holds
a note, or the beat tracker lost a beat or counted one twice. The notes alone are not clear enough for that.

The same evidence, summed over the whole song, says which beat starts the bars
when the drums and chord changes leave it open.

The signs of a bar start and the trees that weigh them are those of
:mod:`app.bar_path`, or with drums those of :mod:`app.drummed_bars`. See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
import math

import numpy as np

from app.bar_path import bar_start_odds

_BAR = 4
_HALF = 2
# What a bar of two beats costs against the evidence for the bar lines after it, in log odds.
_HALF_BAR_COST = 11.0
#: The same where drums and bass speak too: then the evidence is much clearer.
DRUMMED_HALF_BAR_COST = 12.0
#: What a beat less or more costs there.
_BEAT_COST = 18.0
#: What half a bar more or less costs where the music goes on after a silence.
RESUMED_COSTS = {_HALF: 6.0, _BAR + _HALF: 6.0}
_MIN_BARS = 16
_MIN_NOTES = 40
# This close to the start or the end, too little music speaks for the other bar lines.
_EDGE_BARS, _DRUMMED_EDGE_BARS = 3, 5


@dataclass(frozen=True, slots=True)
class BarsOfFour:
    """Which beats start a bar, as indexes of beats."""

    first_beat: int  # a beat that starts a bar before any bar of two
    short_bars: tuple[tuple[int, int], ...]  # the beats that start a shorter bar, and how many beats it has
    chance: float  # how much the beats that start bars look like it, on average
    odds: tuple[float, ...]  # for each of the first four beats, how much every fourth beat from it does


def find_bars_of_four(
    notes: Sequence[tuple[float, float, int, float]],
    beats: int,
    *,
    bar_line: int | None = None,
    drummed_odds: np.ndarray | None = None,
    resumed: Collection[int] = (),
) -> BarsOfFour | None:
    """The likeliest bars in ``beats`` beats of music in 4/4, or ``None`` with too little to go by.

    ``notes`` are ``(start, end, midi, weight)`` in beats. ``bar_line`` is a beat
    that the musician made the start of a bar. All bars then move later with
    it, the bars of two among them; it never makes a new one. ``drummed_odds`` are those of
    :mod:`app.drummed_bars`, for every beat. ``resumed`` are the beats at which the music goes on after a silence:
    a half bar there costs little, since the count of a song that stops is easily half a bar off.
    """
    heard = [note for note in notes if -0.5 < note[0] < beats - 0.3]
    if beats < _MIN_BARS * _BAR or len(heard) < _MIN_NOTES:
        return None
    odds = bar_start_odds(heard, beats) if drummed_odds is None else drummed_odds
    steps = {_BAR: 0.0, _HALF: _HALF_BAR_COST}
    if drummed_odds is not None:
        steps = {_BAR: 0.0, _HALF: DRUMMED_HALF_BAR_COST, _BAR - 1: _BEAT_COST, _BAR + 1: _BEAT_COST}
    path = _likeliest(odds, steps, resumed)
    edge = (_EDGE_BARS if drummed_odds is None else _DRUMMED_EDGE_BARS) * _BAR
    early = [following for beat, following in zip(path, path[1:]) if following - beat != _BAR and beat < edge]
    if early:  # the bars count from after it, back to the start
        path = [*range(early[-1] % _BAR, early[-1], _BAR), *(beat for beat in path if beat >= early[-1])]
    short_bars = [
        # A bar of five is a whole one and a single beat.
        (beat, length) if length < _BAR else (beat + _BAR, length - _BAR)
        for beat, length in ((beat, following - beat) for beat, following in zip(path, path[1:]))
        if length != _BAR and edge <= beat <= beats - edge
    ]
    every_fourth = [float(odds[beat::_BAR].mean()) for beat in range(_BAR)]
    if not short_bars:
        first = every_fourth.index(max(every_fourth))
        path = list(range(first, beats, _BAR))
    chance = float(np.mean(1.0 / (1.0 + np.exp(-odds[path]))))
    if bar_line is not None and bar_line >= path[0]:
        later = bar_line - max(beat for beat in path if beat <= bar_line)
        path = [beat + later for beat in path]
        short_bars = [(beat + later, length) for beat, length in short_bars]
    return BarsOfFour(first_beat=path[0], short_bars=tuple(short_bars), chance=round(chance, 3), odds=tuple(every_fourth))


def _likeliest(odds: np.ndarray, steps: Mapping[int, float], resumed: Collection[int] = ()) -> list[int]:
    """The chain of bar starts with the most evidence. ``steps`` says what a bar of each length costs.

    One of two beats, or of six, costs little where it ends with a silence or holds its end, a beat ``resumed``.
    """
    beats = len(odds)
    best = np.full(beats, -math.inf)
    before = np.full(beats, -1)
    for beat in range(beats):
        if beat < _BAR:
            best[beat] = odds[beat]
        costs = {**steps, **RESUMED_COSTS} if any(beat - _BAR < at <= beat for at in resumed) else steps
        for step, cost in costs.items():
            if beat >= step and best[beat - step] - cost + odds[beat] > best[beat]:
                best[beat] = best[beat - step] - cost + odds[beat]
                before[beat] = beat - step
    last = max(range(beats - _BAR, beats), key=lambda beat: best[beat])
    chain = [last]
    while before[chain[-1]] >= 0:
        chain.append(int(before[chain[-1]]))
    return chain[::-1]


__all__ = ["BarsOfFour", "find_bars_of_four"]
