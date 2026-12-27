"""Where the same music comes again, and whether the bar lines of a song agree with it.

A verse, a chorus or a riff that is played again starts its bars at the same places. When the bars are counted wrong
somewhere, everything after it lies half a bar off, and the second chorus has its bar lines elsewhere than the first.
That is evidence from far apart in the song, which no single beat has.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import math

import numpy as np

_BAR = 4
#: So many beats are compared: four bars.
_WINDOW = 4 * _BAR
#: How much the highest note, the lowest and all notes together count.
_WEIGHTS = (0.3, 0.2, 0.5)
_HIGHEST_BASS = 55
#: Less alike than this, from 0 to 1, it is other music.
_LEAST_ALIKE = 0.6
#: So much more alike than at any other place of the bar, and a repeat is fully sure of the place.
_SURE_LEAD = 0.1


@dataclass(frozen=True, slots=True)
class Repeats:
    """For every beat the one around which the music is most alike, and how sure its place in the bar is (0 to 1)."""

    other: np.ndarray
    sure: np.ndarray

    def agreement(self, starts: Sequence[int]) -> float:
        """How many beats have their repeat at the same place of the bar, less those that have it elsewhere."""
        beats = np.arange(len(self.other))
        lines = np.asarray(starts)
        before = np.searchsorted(lines, beats, side="right") - 1
        place = np.where(before >= 0, beats - lines[before], (beats - lines[0]) % _BAR)
        return float((self.sure * np.where(place == place[self.other], 1.0, -1.0)).sum())


def find_repeats(notes: Sequence[tuple[float, float, int, float]], beats: int) -> Repeats:
    """Look for the repeats in ``beats`` beats of music; ``notes`` are ``(start, end, midi, weight)`` in beats."""
    sound = _sound(notes, beats)
    alike = sum(weight * sound[:, row] @ sound[:, row].T for row, weight in enumerate(_WEIGHTS))
    # For each of the four distances within a bar, the most similar place that is so far away.
    best, partner = np.zeros((_BAR, beats)), np.zeros((_BAR, beats), dtype=int)
    for apart in range(_WINDOW, beats - _WINDOW):
        along = np.convolve(np.diagonal(alike, apart), np.full(_WINDOW, 1.0 / _WINDOW), "same")
        here = np.arange(len(along))
        for one, distance in ((here, apart), (here + apart, -apart)):
            row = distance % _BAR
            better = along > best[row, one]
            best[row, one[better]] = along[better]
            partner[row, one[better]] = one[better] + distance
    here = np.arange(beats)
    first = best.argmax(axis=0)
    most = best[first, here]
    best[first, here] = 0.0
    lead = np.clip((most - best.max(axis=0)) / _SURE_LEAD, 0.0, 1.0)
    return Repeats(other=partner[first, here], sure=np.where(most >= _LEAST_ALIKE, lead, 0.0))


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


__all__ = ["Repeats", "find_repeats"]
