"""Whether a beat tracker counted the quarter notes of a song without drums, or its eighths.

A tracker likes about 115 beats a minute. A ballad at 60 is therefore often counted at 120, and written like that
every bar is half a bar and every note twice as long as it should be. Without a drummer the notes have to say it.
So the song is laid over one bar of four quarters for each of the twelve ways to count it (four pulses to the bar
or eight, from any of them), as in ``app/groove_bars.py``. What falls on every sixteenth of that bar, how far the
harmony moves on each beat, how much bars seem to start there and how long the bar lasts go to small decision trees.

The trees are made by ``scripts/train_pulse_level.py``, from written songs and from what PopEx hears of played and sung
ones; see docs/free-bars.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
import json
import math
from pathlib import Path

import numpy as np

from app.metre_from_notes import harmony_moves, moves_by_place
from app.small_trees import Trees, load_trees, probabilities

PULSE_LEVEL_VERSION = "pulse-level-v2"
_MODEL_PATH = Path(__file__).with_name("models") / "pulse-level-v2.json"
FEATURE_COUNT = 55
BEATS_PER_BAR = 4
LENGTHS = (4, 8)  # pulses per bar: they are quarters, or eighths
QUARTERS, PERHAPS_EIGHTHS, EIGHTHS = "quarters", "perhaps-eighths", "eighths"
_SLOTS = 16
# Notes below G3 can carry the bass, of a bass player or a left hand.
_LOW_MIDI = 55
_TOGETHER = 0.1  # pulses
# Slower pulses would be eighths of a song under 48 beats a minute; the trees know none.
SLOWEST_EIGHTHS_BPM = 96.0
# Chords that are only held tell nothing: notes must start on this share of the pulses.
_LEAST_STRUCK = 0.5
# Quarters at 120 and eighths at 60 can sound alike, and then the tracked tempo stays: the likeliest way with
# eighths must be this many times as likely as the likeliest without.
_EIGHTHS_LEAD = 1.35
# From this lead on, the slower way is right about every other time, so the musician is told of it. A slow song
# with a lead below it is in two.
_PERHAPS_LEAD = 0.22
# Such a lead is not asked of fast pulses with next to nothing between them.
_FAST_BPM, _FEW_BETWEEN = 125.0, 0.2

Notes = Sequence[tuple[float, float, int, float]]  # start and end in pulses, midi, weight


def pulse_level(notes: Notes, pulses: int, pulse_seconds: float, starts: np.ndarray) -> str:
    """``EIGHTHS`` when only every other pulse is clearly a beat, ``PERHAPS_EIGHTHS`` when it may well be, or ``QUARTERS``.

    ``starts`` says in log odds how much each pulse looks like a bar's first.
    """
    bpm, struck = 60.0 / pulse_seconds, {round(note[0]) for note in notes}
    if bpm < SLOWEST_EIGHTHS_BPM or len(struck) < _LEAST_STRUCK * pulses:
        return QUARTERS
    between = sum(0.15 < note[0] % 1 < 0.85 for note in notes) / len(notes)
    lead = 1.0 if bpm >= _FAST_BPM and between <= _FEW_BETWEEN else _EIGHTHS_LEAD
    ways, signs = pulse_signs(notes, pulses, pulse_seconds, starts)
    chances = probabilities(_model(), signs)
    eighths = np.array([length == 2 * BEATS_PER_BAR for length, _first in ways])
    slower, tracked = chances[eighths].max(), chances[~eighths].max()
    return EIGHTHS if slower > lead * tracked else PERHAPS_EIGHTHS if slower > _PERHAPS_LEAD * tracked else QUARTERS


def bars_of_four(notes: Notes, pulses: int, pulse_seconds: float, starts: np.ndarray) -> bool:
    """Whether four beats make a bar and not two, asked of a song laid out in the eighths of its beats.

    A bar of two beats is a bar of four eighths, so this is the same question, and in doubt the answer is four:
    few songs are in two.
    """
    ways, signs = pulse_signs(notes, pulses, pulse_seconds, starts)
    chances = probabilities(_model(), signs)
    four = np.array([length == 2 * BEATS_PER_BAR for length, _first in ways])
    return bool(chances[four].max() > _PERHAPS_LEAD * chances[~four].max())


def pulse_signs(
    notes: Notes, pulses: int, pulse_seconds: float, starts: np.ndarray
) -> tuple[list[tuple[int, int]], np.ndarray]:
    """Every way to count the song, as ``(pulses per bar, first pulse)``, and a description of each."""
    onsets, weights = np.array([note[0] for note in notes]), np.array([note[3] for note in notes])
    voices = ((low_onsets(notes), None), (onsets, weights))
    changes = {span: harmony_moves(notes, pulses, span) for span in (1, 2, 4, 8)}
    ways, rows = [], []
    for length in LENGTHS:
        beat = length // BEATS_PER_BAR
        filled = [
            np.bincount(np.rint(times / length * _SLOTS).astype(int) % _SLOTS, weights=weight, minlength=_SLOTS)
            * length / pulses
            for times, weight in voices
        ]
        leans = np.array([starts[first::length].mean() for first in range(length)])
        moves = [moves_by_place(changes[span], length) for span in (beat, 2 * beat, 4 * beat)]
        for first in range(length):
            beats = [(first + step * beat) % length for step in range(BEATS_PER_BAR)]
            opposite = beats[2]
            ways.append((length, first))
            rows.append(np.concatenate([
                *(np.roll(slots, -first * _SLOTS // length) for slots in filled),
                leans[beats], *(move[beats] for move in moves),
                [leans[first] - leans[opposite], *(move[first] - move[opposite] for move in moves)],
                [leans[first] - np.delete(leans, first).max(), math.log(length * pulse_seconds), length],
            ]))  # fmt: skip
    return ways, np.array(rows)


def low_onsets(notes: Notes) -> np.ndarray:
    """Where a low note starts with nothing lower beside it."""
    ordered = sorted(notes, key=lambda note: note[0])
    onsets, pitches = np.array([note[0] for note in ordered]), np.array([note[2] for note in ordered])
    first, last = np.searchsorted(onsets, onsets - _TOGETHER), np.searchsorted(onsets, onsets + _TOGETHER)
    return np.array(
        [
            onset
            for onset, midi, a, b in zip(onsets, pitches, first, last)
            if midi < _LOW_MIDI and pitches[a:b].min() >= midi
        ],
        dtype=float,
    )


@lru_cache(maxsize=1)
def _model() -> Trees:
    saved = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != PULSE_LEVEL_VERSION or saved["features"] != FEATURE_COUNT:
        raise RuntimeError("The pulse model does not match this version of PopEx.")
    return load_trees(saved)


__all__ = [
    "BEATS_PER_BAR", "EIGHTHS", "FEATURE_COUNT", "LENGTHS", "PERHAPS_EIGHTHS", "PULSE_LEVEL_VERSION", "QUARTERS",
    "SLOWEST_EIGHTHS_BPM", "bars_of_four", "low_onsets", "pulse_level", "pulse_signs",
]  # fmt: skip
