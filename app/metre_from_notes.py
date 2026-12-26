"""How many beats make a bar, heard from the notes alone.

Without drums, nothing marks the beat but the music itself. Still, chords and
bass notes change at the start of a bar, and long notes begin there. This module
takes the pulse a beat tracker followed, which in slow music is often the eighth
note, and weighs how such clues repeat every two, three, four, six or eight
pulses. The weights were fitted on 1,909 passages from 1,032 public-domain songs
of the OpenScore Lieder Corpus (CC0), each read at the quarter and at the eighth
note.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

# Harmony change over one, two and four pulses; a low note and its length; the
# length of the highest note; how much is struck.
_CLUES = ("change1", "change2", "change4", "low", "low_length", "top_length", "weight")
# A bar as a number of pulses, and the periods that make it up. Six pulses are
# three pairs (3/4 followed in eighths) or two threes (6/8).
_BARS: dict[str, tuple[int, tuple[int, ...]]] = {
    "2": (2, (2,)),
    "3": (3, (3,)),
    "4": (4, (2, 4)),
    "3x2": (6, (2, 6)),
    "2x3": (6, (3, 6)),
    "8": (8, (2, 4, 8)),
}
_WEIGHTS = np.array(
    [
        [2.11, 1.19, 0.49, 0.28, 1.41, 1.89, 0.95],  # every two pulses
        [1.71, 1.30, 0.54, 0.74, 1.18, 1.69, 0.83],  # every three
        [0.65, 0.95, 1.46, 0.13, 0.68, 0.81, 0.98],  # every four, six or eight
    ]
)
_BIAS = {"2": 1.95, "3": 1.13, "4": 0.44, "3x2": -0.53, "2x3": -1.22, "8": -1.77}
_ON_PULSE = 0.2
_LONGEST = 8.0
_CLIP = 1.5
_LEAST_CHANGE = 0.05


def note_clues(notes: Sequence[tuple[float, float, int, float]], pulses: int) -> np.ndarray:
    """One row per clue, one column per pulse. ``notes`` start and end in pulses."""
    values = np.zeros((len(_CLUES), pulses))
    sounding = np.zeros((pulses, 12))
    low: list[tuple[int, float] | None] = [None] * pulses
    top: list[tuple[int, float] | None] = [None] * pulses
    for start, end, midi, weight in notes:
        start, end = max(0.0, start), min(float(pulses), end)
        if end <= start:
            continue
        for pulse in range(int(start), min(pulses, math.ceil(end))):
            sounding[pulse, midi % 12] += max(0.0, min(end, pulse + 1) - max(start, pulse)) * weight
        nearest = round(start)
        if abs(start - nearest) <= _ON_PULSE and nearest < pulses:
            length = min(_LONGEST, end - start)
            values[6, nearest] += weight
            lowest, highest = low[nearest], top[nearest]
            if lowest is None or midi < lowest[0]:
                low[nearest] = (midi, length)
            if highest is None or midi > highest[0]:
                top[nearest] = (midi, length)
    total = np.vstack([np.zeros(12), np.cumsum(sounding, axis=0)])
    for row, span in enumerate((1, 2, 4)):
        for pulse in range(span, min(pulses, pulses - span + 1)):
            before, after = total[pulse] - total[pulse - span], total[pulse + span] - total[pulse]
            size = math.sqrt(float(before @ before) * float(after @ after))
            values[row, pulse] = 1.0 - float(before @ after) / size if size > 0 else 0.0
    lows = [entry[0] for entry in low if entry is not None]
    usual_low = float(np.median(lows)) if lows else 0.0
    for pulse in range(pulses):
        lowest, highest = low[pulse], top[pulse]
        if lowest is not None and lowest[0] <= usual_low + 5:
            values[3, pulse], values[4, pulse] = 1.0, lowest[1]
        if highest is not None:
            values[5, pulse] = highest[1]
    return values


def _contrasts(values: np.ndarray, bar: str, period: int) -> np.ndarray:
    """How much more of each clue falls on each place in ``period`` than on places of the same strength."""
    place = np.arange(values.shape[1]) % period
    means = np.stack([values[:, place == index].mean(axis=1) for index in range(period)], axis=1)
    usual = np.abs(values).mean(axis=1, keepdims=True) + 1e-9
    if period in (2, 3):
        others = (means.sum(axis=1, keepdims=True) - means) / (period - 1)
    elif period == 6 and bar == "3x2":
        others = (np.roll(means, -2, axis=1) + np.roll(means, -4, axis=1)) / 2
    else:
        others = np.roll(means, -(period // 2), axis=1)
    return np.clip((means - others) / usual, -_CLIP, _CLIP)


def bar_chances(notes: Sequence[tuple[float, float, int, float]], pulses: int) -> dict[tuple[str, int], float]:
    """How likely each kind of bar is, starting on each of its pulses."""
    values = note_clues(notes, pulses)
    scores: dict[tuple[str, int], float] = {}
    for bar, (length, periods) in _BARS.items():
        total = np.full(length, _BIAS[bar])
        for period in periods:
            contrast = _WEIGHTS[{2: 0, 3: 1}.get(period, 2)] @ _contrasts(values, bar, period)
            total += contrast[np.arange(length) % period]
        scores.update({(bar, pulse): float(total[pulse]) for pulse in range(length)})
    highest = max(scores.values())
    chances = {key: math.exp(score - highest) for key, score in scores.items()}
    whole = sum(chances.values())
    return {key: chance / whole for key, chance in chances.items()}


def harmony_moves(notes: Sequence[tuple[float, float, int, float]], pulses: int, span: int) -> np.ndarray:
    """How much the notes of the ``span`` pulses before and after each pulse differ, from 0 to 1."""
    sounding = np.zeros((pulses + 1, 12))
    for start, end, midi, weight in notes:
        start, end = max(0.0, start), min(float(pulses), end)
        if end > start:
            places = np.arange(int(start), math.ceil(end))
            sounding[places + 1, midi % 12] += (np.minimum(end, places + 1) - np.maximum(start, places)) * weight
    total = np.cumsum(sounding, axis=0)
    changes = np.full(pulses + 1, np.nan)
    at = np.arange(span, pulses - span + 1)
    before, after = total[at] - total[at - span], total[at + span] - total[at]
    size = np.sqrt((before**2).sum(axis=1) * (after**2).sum(axis=1))
    changes[at] = np.where(size > 0, 1 - (before * after).sum(axis=1) / np.maximum(size, 1e-9), np.nan)
    return changes


def moves_by_place(changes: np.ndarray, length: int) -> np.ndarray:
    """The mean change at each pulse of the bar, against the mean of all."""
    known = np.isfinite(changes)
    usual = max(_LEAST_CHANGE, float(changes[known].mean())) if known.any() else 1.0
    places = [changes[first::length][known[first::length]] for first in range(length)]
    return np.array([place.mean() / usual if len(place) else 1.0 for place in places])


__all__ = ["bar_chances", "harmony_moves", "moves_by_place", "note_clues"]
