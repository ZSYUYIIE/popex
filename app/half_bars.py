"""Where the bars of a song in 4/4 start, and single shorter bars among them.

Songs often put half a bar before a chorus. Counted in fours, every bar after
it starts on beat 3. The harmony, the bass and the held notes show it: up to
some place they speak for one set of bar lines, and after it for the set two
beats later. The bars are the likeliest path through the beats, four beats at
a time; now and then a bar may have two, at a price high enough that songs
without one keep their bars.

Where drums and bass speak too, a bar may also have three beats, or a single beat may follow it: a singer holds
a note, or the beat tracker lost a beat or counted one twice. The notes alone are not clear enough for that.

Music that comes again says it from far away: the second chorus has its bar lines where the first has them
(:mod:`app.repeats`). A shorter bar is moved, left out or put in where the repeats and the beats together ask for it.

The same evidence, summed over the whole song, says which beat starts the bars
when the drums and chord changes leave it open.

The signs of a bar start and the trees that weigh them are those of
:mod:`app.bar_path`, or with drums those of :mod:`app.drummed_bars`. See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import math

import numpy as np

from app.bar_path import bar_start_odds
from app.repeats import Repeats, find_repeats

_BAR = 4
_HALF = 2
# What a bar of two beats costs against the evidence for the bar lines after it, in log odds.
_HALF_BAR_COST = 11.0
#: The same where drums and bass speak too: then the evidence is much clearer.
DRUMMED_HALF_BAR_COST = 9.0
#: What a beat less or more costs there.
_BEAT_COST = 16.0
_MIN_BARS = 16
_MIN_NOTES = 40
# This close to the start or the end, too little music speaks for the other bar lines.
_EDGE_BARS, _DRUMMED_EDGE_BARS = 3, 5
#: What a beat counts whose repeat has the same place in the bar; the same against the bars where it has another.
_REPEAT_WORTH = 0.5
#: So many bars a shorter bar is moved at once, and so many changes are made at most.
_MOVED_BARS, _MOST_CHANGES = 6, 12
#: The window of a repeat is a bar unsure of the place; so near the beats alone say which bar is the shorter one.
_PLACED_BARS = 1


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
) -> BarsOfFour | None:
    """The likeliest bars in ``beats`` beats of music in 4/4, or ``None`` with too little to go by.

    ``notes`` are ``(start, end, midi, weight)`` in beats. ``bar_line`` is a beat
    that the musician made the start of a bar. All bars then move later with
    it, the bars of two among them; it never makes a new one. ``drummed_odds`` are those of
    :mod:`app.drummed_bars`, for every beat.
    """
    heard = [note for note in notes if -0.5 < note[0] < beats - 0.3]
    if beats < _MIN_BARS * _BAR or len(heard) < _MIN_NOTES:
        return None
    odds = bar_start_odds(heard, beats) if drummed_odds is None else drummed_odds
    steps = {_BAR: 0.0, _HALF: _HALF_BAR_COST}
    if drummed_odds is not None:
        steps = {_BAR: 0.0, _HALF: DRUMMED_HALF_BAR_COST, _BAR - 1: _BEAT_COST, _BAR + 1: _BEAT_COST}
    path = _with_repeats(_likeliest(odds, steps), odds, steps, find_repeats(heard, beats))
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


def _likeliest(odds: np.ndarray, steps: Mapping[int, float]) -> list[int]:
    """The chain of bar starts with the most evidence. ``steps`` says what a bar of each length costs."""
    beats = len(odds)
    best = np.full(beats, -math.inf)
    before = np.full(beats, -1)
    for beat in range(beats):
        if beat < _BAR:
            best[beat] = odds[beat]
        for step, cost in steps.items():
            if beat >= step and best[beat - step] - cost + odds[beat] > best[beat]:
                best[beat] = best[beat - step] - cost + odds[beat]
                before[beat] = beat - step
    last = max(range(beats - _BAR, beats), key=lambda beat: best[beat])
    chain = [last]
    while before[chain[-1]] >= 0:
        chain.append(int(before[chain[-1]]))
    return chain[::-1]


def _with_repeats(path: list[int], odds: np.ndarray, steps: Mapping[int, float], repeats: Repeats) -> list[int]:
    """The bar starts changed, one shorter bar at a time, as long as the beats and the repeats together gain by it."""
    if not repeats.sure.any():
        return path
    beats = len(odds)

    def starts(first: int, shorter: Mapping[int, int]) -> list[int]:
        lines = [first]
        while (line := lines[-1] + shorter.get(len(lines) - 1, _BAR)) < beats:
            lines.append(line)
        return lines

    def worth(bars: tuple[int, dict[int, int]]) -> float:
        lines = starts(*bars)
        cost = sum(steps[length] for length in bars[1].values())
        return float(odds[lines].sum()) - cost + _REPEAT_WORTH * repeats.agreement(lines)

    lengths = [after - before for before, after in zip(path, path[1:])]
    found = path[0], {bar: length for bar, length in enumerate(lengths) if length != _BAR}
    best = max([found, *((first, {}) for first in range(_BAR))], key=worth)
    inside = range(_DRUMMED_EDGE_BARS, beats // _BAR - _DRUMMED_EDGE_BARS)
    for _change in range(_MOST_CHANGES):
        first, shorter = best
        others = [(first, {**shorter, bar: _HALF}) for bar in inside if bar not in shorter]
        others.append(((first + _HALF) % _BAR, shorter))
        for bar, length in shorter.items():
            rest = {other: beats_in for other, beats_in in shorter.items() if other != bar}
            others += [(first, rest), ((first + _HALF) % _BAR, rest), ((first - length) % _BAR, rest)]
            others += [
                (first, {**rest, bar + by: length})
                for by in range(-_MOVED_BARS, _MOVED_BARS + 1)
                if by and bar + by in inside and bar + by not in rest
            ]
        better = max(others, key=worth)
        if worth(better) <= worth(best) + 1e-9:
            break
        best = better
    # Repeats compare four bars at a time: between neighbouring bars the beats say which one is shorter.
    first, shorter = best
    for bar, length in sorted(shorter.items()):
        rest = {other: beats_in for other, beats_in in shorter.items() if other != bar}
        near = [bar, *(bar + by for by in range(-_PLACED_BARS, _PLACED_BARS + 1) if by and bar + by in inside and bar + by not in rest)]
        place = max(near, key=lambda other: float(odds[starts(first, {**rest, other: length})].sum()))
        shorter = {**rest, place: length}
    return starts(first, shorter)


__all__ = ["BarsOfFour", "find_bars_of_four"]
