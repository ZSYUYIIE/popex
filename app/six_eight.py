"""Bars of three quarter notes that are really six eighths in two groups: 6/8, not 3/4.

A bar of 3/4 and one of 6/8 last equally long, and a tracker may follow quarter notes in both. What tells
them apart is where the notes and above all the low ones start: on beats 1, 2 and 3, or on the first and
the fourth eighth. Every eighth of the bar is counted over the whole song, and twelve weights turn the
counts into a chance. ``scripts/fit_six_eight.py`` fits them on the art songs of the OpenScore Lieder
Corpus (CC0).

Flowing music fills every eighth, and then the counts say little. So the trees of :mod:`app.three_or_six`, which
also hear where the harmony moves, are asked whether these eighths are six of 6/8 or six of 3/4, and both decide
together. See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence
import math
from typing import NamedTuple

import numpy as np

from app.bar_path import bar_start_odds
from app.three_or_six import EIGHTHS as EIGHTHS_OF_THREE, SIX_EIGHT, three_signs, way_chances

EIGHTHS = 6
#: What each eighth of the bar says, first for all notes and then for the low ones, and the lean against 6/8.
WEIGHTS = (2.2, -0.63, 0.9, 2.09, -0.62, 0.78, 2.56, -0.03, -0.09, 2.6, -0.03, -0.04)
LEAN = -2.85
#: From this chance on the counts alone say 6/8. At it 75% of the songs in 6/8 are found, and 2% of those in 3/4 are taken for one.
SURE = 0.75
#: How much the counts say beside the trees, in log odds.
COUNTS_SAY = 0.2
#: Within a factor of two, 3/4 and 6/8 are both likely.
_DOUBT = math.log(2.0)
#: Low notes, among which the bass is: up to E3.
LOW_MIDI = 52
_NEAR = 0.3  # eighths
_LEAST_NOTES = 40
#: In dotted halves, or a jazz waltz that pushes its second half, the eighths in between stay empty.
_LEAST_BETWEEN = 0.2


def eighth_counts(notes: Sequence[tuple[float, int]]) -> np.ndarray:
    """How many notes, and how many low ones, start on each eighth of the bar; ``notes`` are (quarter beat, MIDI note)."""
    counts = np.zeros((2, EIGHTHS))
    for beat, midi in notes:
        eighth = 2.0 * beat
        if abs(eighth - round(eighth)) <= _NEAR:
            counts[:, round(eighth) % EIGHTHS] += (1, midi <= LOW_MIDI)
    return counts


def signs(counts: np.ndarray) -> np.ndarray:
    """How much more often than an even spread each eighth is played, as logs."""
    return np.log((counts + 1.0) / (counts.sum(axis=1, keepdims=True) / EIGHTHS + 1.0)).ravel()


class Grouping(NamedTuple):
    """How the eighths of a song in bars of three quarters are grouped."""

    start: int  # the eighth on which bars of 6/8 would start, 0 to 2
    in_six: bool | None  # 6/8, 3/4, or ``None`` when there is too little to go by
    doubtful: bool  # the other one is likely too


def eighths_grouped(notes: Sequence[tuple[float, float, int, float]], beats: int, tempo_bpm: float) -> Grouping:
    """Whether bars of three quarters are really in 6/8. ``notes`` are (start, end, MIDI note, weight) in ``beats`` quarters."""
    counts = eighth_counts([(start, midi) for start, _end, midi, _weight in notes])
    eighths = [(2 * start, 2 * end, midi, weight) for start, end, midi, weight in notes if -0.5 < 2 * start < 2 * beats - 0.3]
    if counts[0].sum() < _LEAST_NOTES:
        return Grouping(0, None, False)
    ways, laid = three_signs(eighths, 2 * beats, 30.0 / tempo_bpm, bar_start_odds(eighths, 2 * beats))
    likely = {
        kind: max((chance, first) for (named, first), chance in zip(ways, way_chances(laid)) if named == kind)
        for kind in (SIX_EIGHT, EIGHTHS_OF_THREE)
    }
    start = likely[SIX_EIGHT][1] % 3
    counted = max(signs(np.roll(counts, -first, axis=1)) @ np.array(WEIGHTS) + LEAN for first in range(3))
    says = math.log(likely[SIX_EIGHT][0] / likely[EIGHTHS_OF_THREE][0]) + COUNTS_SAY * (counted - math.log(SURE / (1 - SURE)))
    between = np.roll(counts[0], -start)[[1, 2, 4, 5]].sum()
    return Grouping(start, bool(says > 0 and between >= _LEAST_BETWEEN * counts[0].sum()), bool(abs(says) < _DOUBT))


__all__ = ["COUNTS_SAY", "LEAN", "LOW_MIDI", "SURE", "WEIGHTS", "Grouping", "eighth_counts", "eighths_grouped", "signs"]
