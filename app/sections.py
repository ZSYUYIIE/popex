"""Songs with drums whose parts have different time signatures.

A beat can start a bar of three, four, five or seven. Every way to cut the song into such bars is weighed at once: a bar is
likely where what is played in it comes again one bar earlier or later, and where its first beat looks like the start of a
bar (:mod:`app.drummed_bars`). Changing the length costs something, so a song in one time signature keeps it. See
docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import groupby

import numpy as np

from app.odd_metres import strokes_by_beat

_LENGTHS = (3, 4, 5, 7)
#: What a beat of a bar that comes again counts, a change of length costs, and the odds of a bar's start count. None of
#: 103 songs in one time signature is cut up with them, and with half to twice as much of each at most ten are.
_AGAIN, _CHANGE, _ODDS = 1.5, 8.0, 0.5
#: A time signature that lasts less than this is a shorter bar or two (:mod:`app.half_bars`), or a mistake.
_FEWEST_BARS = 4
_NEVER, _CERTAIN = -1e9, 1e5


def bars_in_sections(
    beats: Sequence[float],
    voices: Sequence[Sequence[float]],
    notes: Sequence[tuple[float, float, int, float]],
    odds: Sequence[float],
    marked: int | None = None,
) -> list[tuple[int, int]] | None:
    """The first beat and the length of every bar, or ``None`` for a song that keeps one time signature.

    ``voices`` and ``notes`` are those of :func:`app.odd_metres.odd_metre`, and ``odds`` says for every beat how much it
    looks like the start of a bar. A bar starts at the beat ``marked``, even where that
    takes an odd bar between two parts. A bar that the song begins inside starts before beat 0.
    """
    count = len(beats)
    played = strokes_by_beat(beats, voices, notes)
    if count < 2 * _FEWEST_BARS * max(_LENGTHS) or not played:
        return None
    played = [voice / np.sqrt((voice**2).sum(axis=1).mean()) for voice in played]
    weighed = np.array(odds, dtype=float)
    if marked is not None:
        weighed[marked] += _CERTAIN
    bars = _likeliest(weighed, {length: _comes_again(played, length) for length in _LENGTHS})
    runs = [(length, len(list(same))) for length, same in groupby(length for _beat, length in bars)]
    if len(runs) < 2 or marked is None and any(number < _FEWEST_BARS for _length, number in runs):
        return None
    first, length = bars[0]
    return [(first - length, length), *bars] if first else bars


def _comes_again(played: Sequence[np.ndarray], length: int) -> np.ndarray:
    """For every beat, how much of it is played ``length`` beats earlier and later, from about -1 to 1."""
    found = np.zeros(len(played[0]))
    for voice in played:
        together = (voice[:-length] * voice[length:]).sum(axis=1) / 2
        found[:-length] += together
        found[length:] += together
    return found / len(played)


def _likeliest(odds: np.ndarray, again: dict[int, np.ndarray]) -> list[tuple[int, int]]:
    count = len(odds)
    added = {length: np.concatenate([[0.0], np.cumsum(again[length])]) for length in _LENGTHS}
    # The best worth of bars that end before a beat, the last of them of this length, and the bar that got there.
    best = {length: np.full(count + 1, _NEVER) for length in _LENGTHS}
    came: dict[tuple[int, int], tuple[int, int]] = {}
    for length in _LENGTHS:
        best[length][: max(_LENGTHS)] = 0.0  # the song may begin inside a bar
    for beat in range(count):
        likeliest = max(_LENGTHS, key=lambda length: best[length][beat])
        for length in _LENGTHS:
            worth, before = best[length][beat], length
            if best[likeliest][beat] - _CHANGE > worth:
                worth, before = best[likeliest][beat] - _CHANGE, likeliest
            if worth <= _NEVER / 2:
                continue
            end = min(beat + length, count)
            worth += _ODDS * odds[beat] + _AGAIN * (added[length][end] - added[length][beat])
            if worth > best[length][end]:
                best[length][end], came[length, end] = worth, (beat, before)
    length, end, bars = max(_LENGTHS, key=lambda length: best[length][count]), count, []
    while (length, end) in came:
        beat, before = came[length, end]
        bars.append((beat, length))
        length, end = before, beat
    return bars[::-1]


__all__ = ["bars_in_sections"]
