"""Bars of three quarter notes that are really six eighths in two groups: 6/8, not 3/4.

A bar of 3/4 and one of 6/8 last equally long, and a tracker may follow quarter notes in both. What tells
them apart is where the notes and above all the low ones start: on beats 1, 2 and 3, or on the first and
the fourth eighth. Every eighth of the bar is counted over the whole song, and twelve weights turn the
counts into a chance. ``scripts/fit_six_eight.py`` fits them on the art songs of the OpenScore Lieder
Corpus (CC0). See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

EIGHTHS = 6
#: What each eighth of the bar says, first for all notes and then for the low ones, and the lean against 6/8.
WEIGHTS = (2.2, -0.63, 0.9, 2.09, -0.62, 0.78, 2.56, -0.03, -0.09, 2.6, -0.03, -0.04)
LEAN = -2.85
#: From this chance on the bars are written in 6/8. At it 75% of the songs in 6/8 are found, and 2% of those in 3/4 are taken for one.
SURE = 0.75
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


def six_eight_start(notes: Sequence[tuple[float, int]]) -> tuple[int, bool | None]:
    """On which eighth bars of 6/8 would start (0 to 2), and whether they are in 6/8: yes, no, or ``None`` when it is not clear."""
    counts = eighth_counts(notes)
    if counts[0].sum() < _LEAST_NOTES:
        return 0, None
    chances = [
        1.0 / (1.0 + np.exp(-(signs(np.roll(counts, -start, axis=1)) @ np.array(WEIGHTS) + LEAN))) for start in range(3)
    ]
    start = int(np.argmax(chances))
    between = np.roll(counts[0], -start)[[1, 2, 4, 5]].sum()
    if chances[start] < 0.5:
        return start, False
    return start, True if chances[start] >= SURE and between >= _LEAST_BETWEEN * counts[0].sum() else None


__all__ = ["LEAN", "LOW_MIDI", "SURE", "WEIGHTS", "eighth_counts", "signs", "six_eight_start"]
