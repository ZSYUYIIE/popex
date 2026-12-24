"""Which hand plays each note of an accompaniment written on two staves.

A split at middle C tears a chord that lies across it apart: one note alone in the treble, the rest high in the
bass, each with rests of its own. A player takes such a chord in one hand. So every moment gets a split of its own.
The best splits are found together, over the whole song, from what each one costs:

- a hand that has to reach more than an octave;
- a chord within an octave that is shared between the hands;
- hands that lie close together where there is a gap elsewhere;
- notes far below the treble staff or far above the bass staff;
- moving the hands, which costs less after a pause.

The weights were set on piano parts of the OpenScore Lieder Corpus (CC0) and checked on others with
``scripts/check_two_hands.py``; see docs/engraving.md.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

#: The right hand takes the notes from the split on.
_SPLITS = np.arange(45, 78)
_OCTAVE = 12
#: Below the first the treble staff, and above the second the bass staff, needs a second ledger line.
_TREBLE_FROM, _BASS_TO = 56, 58
_LEDGER, _REACH, _SHARED, _GAP, _MOVE, _PAUSE_BEATS = 0.2, 4.0, 1.5, 0.15, 1.0, 4.0


def right_hand(notes: Sequence[Mapping[str, Any]]) -> list[bool]:
    """For each note, whether the right hand plays it."""
    if not notes:
        return []
    beats = np.array([note["quantizedBeat"] for note in notes], dtype=float)
    pitch = np.array([note["midiNote"] for note in notes])
    order = np.lexsort((pitch, beats))
    onsets, first, moment = np.unique(beats[order], return_index=True, return_inverse=True)
    costs = _split_costs(pitch[order], first)
    moving = _MOVE * np.abs(_SPLITS[:, None] - _SPLITS[None])
    came_from = np.zeros(costs.shape, dtype=int)
    best = costs[0]
    for index in range(1, len(onsets)):
        ways = best[:, None] + moving * np.exp((onsets[index - 1] - onsets[index]) / _PAUSE_BEATS)
        came_from[index] = ways.argmin(axis=0)
        best = ways.min(axis=0) + costs[index]
    split = int(best.argmin())
    chosen = np.zeros(len(onsets), dtype=int)
    for index in range(len(onsets) - 1, -1, -1):
        chosen[index] = _SPLITS[split]
        split = came_from[index][split]
    right = np.empty(len(notes), dtype=bool)
    right[order] = pitch[order] >= chosen[moment]
    return right.tolist()


def _split_costs(pitch: np.ndarray, first: np.ndarray) -> np.ndarray:
    """What every split costs at every moment; ``pitch`` rises within a moment, which begins at ``first``."""
    note = pitch[:, None]
    right = note >= _SPLITS
    ledger = np.where(right, np.maximum(0, _TREBLE_FROM - note), np.maximum(0, note - _BASS_TO))
    lowest, highest = np.minimum.reduceat(pitch, first)[:, None], np.maximum.reduceat(pitch, first)[:, None]
    lowest_right = np.minimum.reduceat(np.where(right, note, 999), first)
    highest_left = np.maximum.reduceat(np.where(right, -999, note), first)
    any_right, any_left = lowest_right < 999, highest_left > -999
    too_far = np.where(any_right, np.maximum(0, highest - lowest_right - _OCTAVE), 0)
    too_far = too_far + np.where(any_left, np.maximum(0, highest_left - lowest - _OCTAVE), 0)
    both = any_right & any_left
    apart = np.where(both, np.minimum(lowest_right - highest_left, _OCTAVE), 0)
    return (
        _LEDGER * np.add.reduceat(ledger, first)
        + _REACH * too_far
        + _SHARED * (both & (highest - lowest <= _OCTAVE))
        - _GAP * apart
    )


__all__ = ["right_hand"]
