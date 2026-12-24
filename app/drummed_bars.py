"""How much every beat of a song in 4/4 with drums looks like the start of a bar.

One pop song in three has a bar of two beats somewhere, mostly before a chorus. Every bar line after it lies on
beat 3 when the bars are simply counted in fours. The notes alone seldom show the place clearly
(:mod:`app.bar_path` learned from art songs without drums). The drummer and the bass do: they start their pattern
anew there, often after a fill.

Each beat is described by the notes around it, by the kicks, snares, other drums and bass notes on the sixteenths
up to two beats before and after it, and by how much is struck just before and after. Small decision trees say how
likely a bar starts there; :mod:`app.half_bars` finds the likeliest path. The trees are made by
``scripts/train_drummed_bars.py`` from pop songs with annotated bar lines; see docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from app.bar_path import FEATURE_COUNT as NOTE_COUNT, bar_signs, bar_start_odds
from app.small_trees import Trees, load_trees, probabilities

DRUMMED_BARS_VERSION = "drummed-bars-v1"
_MODEL_PATH = Path(__file__).with_name("models") / f"{DRUMMED_BARS_VERSION}.json"
_PER_BEAT = 4  # sixteenths
#: How many sixteenths around the beat are looked at, for kicks, snares and toms, other drums, and the bass.
_REACH = (8, 8, 8, 4)
#: Stretches of beats, from and to, in which the hits are counted against the usual number.
_STRETCHES = ((-1, 0), (-2, 0), (0, 1), (0, 2), (-4, -2))
_MARGIN = 8 * _PER_BEAT
FEATURE_COUNT = NOTE_COUNT + sum(2 * reach + 1 for reach in _REACH) + len(_REACH) * len(_STRETCHES) + 1
_LEAST_CHANCE = 1e-3
#: The trees learned from made-up drummers, which are clearer than real ones, so the trees of :mod:`app.bar_path`,
#: which hear the notes only, keep a say of their own. How much each counts was chosen on 103 songs.
_DRUMMED_SHARE, _NOTES_SHARE = 0.6, 0.7


def beat_signs(
    notes: Sequence[tuple[float, float, int, float]],
    beats: int,
    beat_seconds: float,
    kicks: Sequence[float],
    snares: Sequence[float],
    others: Sequence[float],
    bass: Sequence[float],
) -> np.ndarray:
    """Describe every beat. ``notes`` are ``(start, end, midi, weight)``; every time is counted in beats."""
    columns = [bar_signs([note for note in notes if -0.5 < note[0] < beats - 0.3], beats)]
    places = np.arange(beats) * _PER_BEAT + _MARGIN
    for hits, reach in zip((kicks, snares, others, bass), _REACH):
        struck = np.zeros(beats * _PER_BEAT + 2 * _MARGIN)
        inside = np.array([hit for hit in hits if -0.5 < hit < beats], dtype=float)
        struck[np.rint(inside * _PER_BEAT).astype(int) + _MARGIN] = 1.0
        columns.append(np.stack([struck[places + step] for step in range(-reach, reach + 1)], axis=1))
        count = np.concatenate([[0.0], np.cumsum(struck)])
        usual = struck.sum() / beats + 1e-3
        columns.append(np.stack(
            [(count[places + last * _PER_BEAT] - count[places + first * _PER_BEAT]) / (last - first) / usual for first, last in _STRETCHES],
            axis=1,
        ))
    columns.append(np.full((beats, 1), beat_seconds))
    return np.hstack(columns)


def drummed_bar_odds(
    notes: Sequence[tuple[float, float, int, float]],
    beats: int,
    beat_seconds: float,
    kicks: Sequence[float],
    snares: Sequence[float],
    others: Sequence[float],
    bass: Sequence[float],
) -> np.ndarray:
    """How strongly every beat looks like the start of a bar, in log odds."""
    chances = probabilities(_model(), beat_signs(notes, beats, beat_seconds, kicks, snares, others, bass))
    chances = np.clip(chances, _LEAST_CHANCE, 1 - _LEAST_CHANCE)
    alone = bar_start_odds([note for note in notes if -0.5 < note[0] < beats - 0.3], beats)
    return _DRUMMED_SHARE * np.log(chances / (1 - chances)) + _NOTES_SHARE * alone


@lru_cache(maxsize=1)
def _model() -> Trees:
    saved = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != DRUMMED_BARS_VERSION or saved["signs"] != FEATURE_COUNT:
        raise RuntimeError("The model of bars with drums does not match this version of PopEx.")
    return load_trees(saved)


__all__ = ["DRUMMED_BARS_VERSION", "FEATURE_COUNT", "beat_signs", "drummed_bar_odds"]
