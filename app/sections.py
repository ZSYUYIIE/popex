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
    lengths: Sequence[int] = _LENGTHS,
) -> list[tuple[int, int]] | None:
    """The first beat and the length of every bar, or ``None`` for a song that keeps one time signature.

    ``voices`` and ``notes`` are those of :func:`app.odd_metres.odd_metre`, and ``odds`` says for every beat how much it
    looks like the start of a bar. A bar starts at the beat ``marked``, even where that
    takes an odd bar between two parts. The ``lengths`` are those a bar can have. A bar that the song begins inside starts before beat 0.
    """
    count = len(beats)
    played = strokes_by_beat(beats, voices, notes)
    if count < 2 * _FEWEST_BARS * max(lengths) or not played:
        return None
    played = [voice / np.sqrt((voice**2).sum(axis=1).mean()) for voice in played]
    weighed = np.array(odds, dtype=float)
    if marked is not None:
        weighed[marked] += _CERTAIN
    bars = _likeliest(weighed, {length: _comes_again(played, length) for length in lengths})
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
    count, lengths = len(odds), tuple(again)
    added = {length: np.concatenate([[0.0], np.cumsum(again[length])]) for length in lengths}
    # The best worth of bars that end before a beat, the last of them of this length, and the bar that got there.
    best = {length: np.full(count + 1, _NEVER) for length in lengths}
    came: dict[tuple[int, int], tuple[int, int]] = {}
    for length in lengths:
        best[length][: max(lengths)] = 0.0  # the song may begin inside a bar
    for beat in range(count):
        likeliest = max(lengths, key=lambda length: best[length][beat])
        for length in lengths:
            worth, before = best[length][beat], length
            if best[likeliest][beat] - _CHANGE > worth:
                worth, before = best[likeliest][beat] - _CHANGE, likeliest
            if worth <= _NEVER / 2:
                continue
            end = min(beat + length, count)
            worth += _ODDS * odds[beat] + _AGAIN * (added[length][end] - added[length][beat])
            if worth > best[length][end]:
                best[length][end], came[length, end] = worth, (beat, before)
    length, end, bars = max(lengths, key=lambda length: best[length][count]), count, []
    while (length, end) in came:
        beat, before = came[length, end]
        bars.append((beat, length))
        length, end = before, beat
    return bars[::-1]



def bars_in_parts(parts: Sequence[tuple[float, float]], end: float, marks: Sequence[tuple[float, float]] = ()) -> list[tuple[float, float]]:
    """The bars of a song whose parts the musician set: each is the place where it starts and the length of its bars.

    Bars are counted from the start of each part up to the next, where a shorter one may be left, and back from the first.
    The ``marks`` are those of :func:`bars_with_marks`.
    """
    place, usual = parts[0]
    bars: list[tuple[float, float]] = []
    while place >= 0:  # one more than the beats need: what sounds may start a little before the first of them
        place -= usual
        bars.insert(0, (place, usual))
    for number, (start, length) in enumerate(parts):
        stop, place = parts[number + 1][0] if number + 1 < len(parts) else end, start
        while place < stop:
            bars.append((place, min(length, stop - place) if number + 1 < len(parts) else length))
            place += length
    return bars_with_marks(bars, marks, parts)


def bars_with_marks(
    bars: Sequence[tuple[float, float]], marks: Sequence[tuple[float, float]], parts: Sequence[tuple[float, float]] | None = None
) -> list[tuple[float, float]]:
    """The bars of a song in parts with single bars of another length, each marked by its first beat and its length.

    A mark counts the bars of its part anew and leaves the other parts as they are. One that starts at a bar line has the
    right bars before it, and the bars after it are counted from its end. One that only ends at a bar line has them after
    it, and the bars before it are counted back. One that does neither goes along to the next bar line. Where no whole bar fits before the next part, that part starts there.
    Without ``parts``, each as its start and the length of its bars, bars of one length that follow each other are one.
    """
    if parts is None:
        runs = [list(same) for _length, same in groupby(bars, key=lambda bar: bar[1])]
        parts = [run[0] for run in runs]
    # Every bar with the number of its part and the length that bars have in it.
    numbers = [max(0, sum(start <= bar[0] for start, _length in parts) - 1) for bar in bars]
    found = [(start, long, number, parts[number][1]) for (start, long), number in zip(bars, numbers)]
    certain = -float("inf")  # bars up to here were marked already
    for start, long in sorted(marks):
        end, last = start + long, found[-1][0] + found[-1][1]
        if start < certain or not found[0][0] <= start < last:
            continue
        lines = {bar[0] for bar in found}
        if start not in lines and end not in lines:  # the bar lines were moved since, and the mark goes along
            start = min((line for line in lines if line > start), default=start)
            end = start + long
        _start, _long, part, usual = next(bar for bar in reversed(found) if bar[0] <= start)
        if start not in lines and end in lines:
            opens = max(certain, min(bar[0] for bar in found if bar[2] == part))
            before, place = [], start
            while place > opens:
                place = max(opens, place - usual)
                before.append((place, min(usual, start - place) if not before else before[-1][0] - place, part, usual))
            found = [bar for bar in found if bar[0] < opens] + before[::-1] + [(start, long, part, usual)] + [
                bar for bar in found if bar[0] >= end
            ]
        else:
            kept = [(at, min(length, start - at), *rest) for at, length, *rest in found if at < start]
            later = [bar for bar in found if bar[2] > part and bar[0] >= end]
            counted, place = [(start, long, part, usual)], end
            opens = later[0][0] if later else last
            while place < opens and (not later or opens - place >= usual):
                counted.append((place, usual, part, usual))
                place += usual
            if later and place < opens:
                if len(counted) > 1:
                    counted.append((place, opens - place, part, usual))
                else:  # the next part starts right after the mark
                    _at, _length, part, usual = later[0]
                    after = [bar for bar in later if bar[2] > part]
                    opens = after[0][0] if after else last
                    while place < opens:
                        counted.append((place, min(usual, opens - place) if after else usual, part, usual))
                        place += usual
                    later = after
            found = kept + counted + later
        certain = end
    lines = [*(bar[0] for bar in found), found[-1][0] + found[-1][1]]
    for index in range(1, len(lines) - 2):  # half a beat is no bar, so it gets a beat from the bar before it or after it
        if lines[index + 1] - lines[index] == 0.5:
            if lines[index] - lines[index - 1] >= 2:
                lines[index] -= 1
            elif lines[index + 2] - lines[index + 1] >= 2:
                lines[index + 1] += 1
    return [(start, int(end - start) if (end - start) % 1 == 0 else end - start) for start, end in zip(lines, lines[1:])]


__all__ = ["bars_in_parts", "bars_in_sections", "bars_with_marks"]
