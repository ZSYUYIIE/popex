"""Whether music in threes without drums is in 3/4 or in 6/8, and what the beat tracker counted.

In 6/8 a tracker mostly counts the eighths, and then three of them are half a bar. In 3/4 three pulses are a bar of
quarters, or six are a bar of eighths when it counts twice as fast. All three can sound alike for a few bars, but
hardly for a song. So the song is laid over one bar for each way to count it, as in ``app/pulse_level.py``: what falls
on every place of that bar, how far the harmony moves on it, how much bars seem to start there and how long the bar
lasts go to small decision trees.

The trees are made by ``scripts/train_three_or_six.py`` from written songs; see docs/free-bars.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
import json
import math
from pathlib import Path

import numpy as np

from app.metre_from_notes import harmony_moves, moves_by_place
from app.pulse_level import Notes, low_onsets
from app.small_trees import Trees, load_trees, probabilities

THREE_OR_SIX_VERSION = "three-or-six-v1"
_MODEL_PATH = Path(__file__).with_name("models") / "three-or-six-v1.json"
FEATURE_COUNT = 46
# Three quarters of 3/4, six eighths of 6/8, and the six eighths of 3/4.
QUARTERS, SIX_EIGHT, EIGHTHS = "quarters", "six-eight", "eighths"
KINDS = {QUARTERS: 3, SIX_EIGHT: 6, EIGHTHS: 6}  # pulses per bar
_SLOTS = 12
_BETWEEN = (0.15, 0.85)  # pulses

# From this share of the likeliest way on, 3/4 and 6/8 are both worth a try, and the musician is told so.
_DOUBT = 0.5

Way = tuple[str, int]  # one of KINDS, and the pulse that starts the first bar


def in_threes(
    notes: Notes, pulses: int, pulse_seconds: float, starts: np.ndarray, kinds: Sequence[str] = tuple(KINDS)
) -> tuple[str, bool]:
    """What the pulses of music in threes most likely are, out of ``kinds``, and whether 3/4 and 6/8 are both likely.

    ``starts`` says in log odds how much each pulse looks like a bar's first.
    """
    ways, signs = three_signs(notes, pulses, pulse_seconds, starts)
    chances = way_chances(signs)
    likely = {name: max(chance for (kind, _first), chance in zip(ways, chances) if kind == name) for name in KINDS}
    six_eight, three_four = likely[SIX_EIGHT], max(likely[QUARTERS], likely[EIGHTHS])
    doubtful = min(six_eight, three_four) > _DOUBT * max(six_eight, three_four)
    return max(kinds, key=lambda name: likely[name]), bool(doubtful)


def three_signs(notes: Notes, pulses: int, pulse_seconds: float, starts: np.ndarray) -> tuple[list[Way], np.ndarray]:
    """Every way to count the song, and a description of each. ``notes`` are in pulses."""
    onsets, weights = np.array([note[0] for note in notes]), np.array([note[3] for note in notes])
    voices = ((low_onsets(notes), None), (onsets, weights))
    changes = {span: harmony_moves(notes, pulses, span) for span in (1, 2, 3, 6)}
    between = np.mean((_BETWEEN[0] < onsets % 1) & (onsets % 1 < _BETWEEN[1]))
    ways, rows = [], []
    for number, (kind, length) in enumerate(KINDS.items()):
        filled = [
            np.bincount(np.rint(times / length * _SLOTS).astype(int) % _SLOTS, weights=weight, minlength=_SLOTS)
            * length / pulses
            for times, weight in voices
        ]
        leans = np.array([starts[first::length].mean() for first in range(length)])
        moves = [moves_by_place(changes[span], length) for span in (1, 3, 6)]
        for first in range(length):
            thirds = [(first + step * length // 3) % length for step in range(3)]
            half = (first + 3) % length
            ways.append((kind, first))
            rows.append(np.concatenate([
                *(np.roll(slots, -first * _SLOTS // length) for slots in filled),
                leans[thirds], *(move[thirds] for move in moves),
                [leans[first] - leans[half], *(move[first] - move[half] for move in moves)],
                [leans[first] - np.delete(leans, first).max(), math.log(length * pulse_seconds), length, between, number],
            ]))  # fmt: skip
    return ways, np.array(rows)


def way_chances(signs: np.ndarray) -> np.ndarray:
    """How likely each way of :func:`three_signs` is the right one."""
    return probabilities(_model(), signs)


@lru_cache(maxsize=1)
def _model() -> Trees:
    saved = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != THREE_OR_SIX_VERSION or saved["features"] != FEATURE_COUNT:
        raise RuntimeError("The model for music in threes does not match this version of PopEx.")
    return load_trees(saved)


__all__ = ["EIGHTHS", "FEATURE_COUNT", "KINDS", "QUARTERS", "SIX_EIGHT", "THREE_OR_SIX_VERSION", "in_threes", "three_signs", "way_chances"]
