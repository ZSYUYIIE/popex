"""Where the same music comes again, and whether the bar lines of a song agree with it.

A verse, a chorus or a riff that is played again starts its bars at the same places. When the bars are counted wrong
somewhere, everything after it lies half a bar off, and the second chorus has its bar lines elsewhere than the first.
That is evidence from far apart in the song, which no single beat has.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import math

import numpy as np

#: So many bars are compared.
_WINDOW_BARS = 4
#: How much the highest note, the lowest and all notes together count.
_WEIGHTS = (0.3, 0.2, 0.5)
_HIGHEST_BASS = 55
#: Less alike than this, from 0 to 1, it is other music.
_LEAST_ALIKE = 0.6
#: So much more alike than at any other place of the bar, and a repeat is fully sure of the place.
_SURE_LEAD = 0.1
#: What a pulse counts whose repeat has the same place in the bar, in log odds; the same against the bars where it has
#: another. In bars of eight pulses each counts half.
_REPEAT_WORTH = 0.5
#: So many bars a shorter bar is moved at once, and so many changes are made at most.
_MOVED_BARS, _MOST_CHANGES = 6, 12
#: The window of a repeat is a bar unsure of the place; so near the pulses alone say which bar is the shorter one.
_PLACED_BARS = 1
#: This close to the start or the end no shorter bar is put in.
_EDGE_BARS = 5


@dataclass(frozen=True, slots=True)
class Repeats:
    """For every pulse the one around which the music is most alike, and how sure its place in the bar is (0 to 1)."""

    bar: int  # pulses in a whole bar
    other: np.ndarray
    sure: np.ndarray

    def agreement(self, starts: Sequence[int]) -> float:
        """How many pulses have their repeat at the same place of the bar, less those that have it elsewhere."""
        beats = np.arange(len(self.other))
        lines = np.asarray(starts)
        before = np.searchsorted(lines, beats, side="right") - 1
        place = np.where(before >= 0, beats - lines[before], (beats - lines[0]) % self.bar)
        return float((self.sure * np.where(place == place[self.other], 1.0, -1.0)).sum())


def find_repeats(notes: Sequence[tuple[float, float, int, float]], pulses: int, bar: int = 4) -> Repeats:
    """Look for the repeats in ``pulses`` beats or eighths of music; ``notes`` are ``(start, end, midi, weight)`` in them."""
    sound = _sound(notes, pulses)
    window = _WINDOW_BARS * bar
    alike = sum(weight * sound[:, row] @ sound[:, row].T for row, weight in enumerate(_WEIGHTS))
    # For each distance within a bar, the most similar place that is so far away.
    best, partner = np.zeros((bar, pulses)), np.zeros((bar, pulses), dtype=int)
    for apart in range(window, pulses - window):
        along = np.convolve(np.diagonal(alike, apart), np.full(window, 1.0 / window), "same")
        here = np.arange(len(along))
        for one, distance in ((here, apart), (here + apart, -apart)):
            row = distance % bar
            better = along > best[row, one]
            best[row, one[better]] = along[better]
            partner[row, one[better]] = one[better] + distance
    here = np.arange(pulses)
    first = best.argmax(axis=0)
    most = best[first, here]
    best[first, here] = 0.0
    lead = np.clip((most - best.max(axis=0)) / _SURE_LEAD, 0.0, 1.0)
    return Repeats(bar=bar, other=partner[first, here], sure=np.where(most >= _LEAST_ALIKE, lead, 0.0))


def bars_that_repeat(path: Sequence[int], odds: np.ndarray, steps: Mapping[int, float], repeats: Repeats) -> list[int]:
    """The bar starts of ``path``, changed one odd bar at a time while the pulses and the repeats together gain by it.

    ``odds`` says how much each pulse looks like the start of a bar, and ``steps`` what a bar of each length costs.
    """
    if not repeats.sure.any():
        return list(path)
    pulses, bar, half = len(odds), repeats.bar, repeats.bar // 2
    of_a_pulse = _REPEAT_WORTH * 4 / bar

    def starts(first: int, odd: Mapping[int, int]) -> list[int]:
        lines = [first]
        while (line := lines[-1] + odd.get(len(lines) - 1, bar)) < pulses:
            lines.append(line)
        return lines

    def worth(bars: tuple[int, dict[int, int]]) -> float:
        lines = starts(*bars)
        cost = sum(steps[length] for length in bars[1].values())
        return float(odds[lines].sum()) - cost + of_a_pulse * repeats.agreement(lines)

    lengths = [after - before for before, after in zip(path, path[1:])]
    found = path[0], {place: length for place, length in enumerate(lengths) if length != bar}
    best = max([found, *((first, {}) for first in range(bar))], key=worth)
    inside = range(_EDGE_BARS, pulses // bar - _EDGE_BARS)
    for _change in range(_MOST_CHANGES):
        first, odd = best
        others = [(first, {**odd, place: half}) for place in inside if place not in odd]
        others.append(((first + half) % bar, odd))
        for place, length in odd.items():
            rest = {other: pulses_in for other, pulses_in in odd.items() if other != place}
            others += [(first, rest), ((first + half) % bar, rest), ((first - length) % bar, rest)]
            others += [
                (first, {**rest, place + by: length})
                for by in range(-_MOVED_BARS, _MOVED_BARS + 1)
                if by and place + by in inside and place + by not in rest
            ]
        better = max(others, key=worth)
        if worth(better) <= worth(best) + 1e-9:
            break
        best = better
    # Repeats compare four bars at a time: between neighbouring bars the pulses say which one is shorter.
    first, odd = best
    for place, length in sorted(odd.items()):
        rest = {other: pulses_in for other, pulses_in in odd.items() if other != place}
        near = [place, *(place + by for by in range(-_PLACED_BARS, _PLACED_BARS + 1) if by and place + by in inside and place + by not in rest)]
        chosen = max(near, key=lambda other: float(odds[starts(first, {**rest, other: length})].sum()))
        odd = {**rest, chosen: length}
    return starts(first, odd)


def _sound(notes: Sequence[tuple[float, float, int, float]], beats: int) -> np.ndarray:
    """The pitches of the highest note, of the lowest and of all, in every beat: three rows of length one."""
    sounding: list[list[tuple[int, float]]] = [[] for _ in range(beats)]
    for start, end, midi, _weight in notes:
        first = max(0, round(start))
        for beat in range(first, min(beats, max(first + 1, math.ceil(end - 0.25)))):
            sounding[beat].append((int(midi), max(0.05, min(end, beat + 1) - max(start, beat)) ** 0.5))
    sound = np.zeros((beats, len(_WEIGHTS), 12))
    for rows, together in zip(sound, sounding):
        if not together:
            continue
        highest, lowest = max(midi for midi, _long in together), min(midi for midi, _long in together)
        for midi, long in together:
            rows[2, midi % 12] += long
            if midi >= highest - 1:
                rows[0, midi % 12] += long
            if midi <= lowest + 1 and midi < _HIGHEST_BASS:
                rows[1, midi % 12] += long
    return sound / np.maximum(np.linalg.norm(sound, axis=2, keepdims=True), 1e-9)


__all__ = ["Repeats", "bars_that_repeat", "find_repeats"]
