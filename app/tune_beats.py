"""The beat of a tune that is sung or played alone, from where its notes start.

A beat tracker listens for attacks that come back evenly. A voice or a violin
alone gives it few, and it often counts something else. But the notes themselves
are known well by then, and where tunes put them is no accident: four in ten
start on a beat, a third halfway between two, and more on the last quarter of a
beat than on the first. How long it takes until the next note goes with that
place. ``app/models/tune-beats-v1.json`` holds how common each pair of place and
length is in pop melodies. The beats are the likeliest chain through the notes,
in which the tempo may drift. The tempo that the tracker heard counts as well,
but no more than some notes do.

The table is made by ``scripts/train_tune_beats.py``; see docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

TUNE_BEATS_VERSION = "tune-beats-v1"
_MODEL_PATH = Path(__file__).with_name("models") / "tune-beats-v1.json"

FRAME_SECONDS = 0.01
#: Places in a beat, and lengths to the next note from an eighth of a beat to eight beats, in the table.
PLACES, LENGTHS = 24, 40
SHORTEST, LONGEST = -3.0, 3.0  # log2 of beats
_SLOWEST_BPM, _FASTEST_BPM, _TEMPOS = 45.0, 200.0, 60
_LEAST_NOTES = 12
_LEAST_BEATS = 8
# Most songs go at about 78 beats a minute. This and the tempo heard in the sound count once for the whole tune.
_USUAL_BPM, _USUAL_SPREAD, _USUAL_WEIGHT = 78.0, 0.28, 60.0
_HEARD_SPREAD, _HEARD_WEIGHT = 0.05, 40.0
_CHOSEN_SPREAD, _CHOSEN_WEIGHT = 0.1, 300.0
# The price of moving to a neighbouring tempo from one beat to the next, times the square of the steps.
_DRIFT_COST, _DRIFT_STEPS = 3.0, 3
_NEVER = -1e18


@lru_cache(maxsize=1)
def _table() -> np.ndarray:
    stored = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    table = np.asarray(stored["logOdds"], dtype=np.float64)
    if stored.get("version") != TUNE_BEATS_VERSION or table.shape != (PLACES, LENGTHS):
        raise ValueError("The table of tune beats does not fit this version of PopEx.")
    return table


def _beat_scores(starts: np.ndarray, frames: int, lengths: np.ndarray, table: np.ndarray) -> np.ndarray:
    """How well the notes fit a beat that starts at each frame and has each length."""
    scores = np.zeros((frames, len(lengths)))
    gaps = np.maximum(np.diff(starts), FRAME_SECONDS)
    for column, length in enumerate(lengths):
        beat = length * FRAME_SECONDS
        bins = (np.log2(gaps / beat) - SHORTEST) / (LONGEST - SHORTEST) * LENGTHS - 0.5
        lower = np.floor(bins)
        share = bins - lower
        first, second = (np.clip(edge, 0, LENGTHS - 1).astype(int) for edge in (lower, lower + 1))
        by_place = (1 - share)[:, None] * table[:, first].T + share[:, None] * table[:, second].T
        offsets = np.arange(length)
        for start, places in zip(starts[:-1], by_place):
            latest = int(np.floor(start / FRAME_SECONDS + 1e-9))
            frames_of = latest - offsets
            inside = (frames_of >= 0) & (frames_of < frames)
            place = np.clip((start - frames_of * FRAME_SECONDS) / beat, 0.0, 1.0 - 1e-9) * PLACES - 0.5
            before = np.floor(place)
            part = place - before
            value = (1 - part) * places[before.astype(int) % PLACES] + part * places[(before.astype(int) + 1) % PLACES]
            scores[frames_of[inside], column] += value[inside]
    return scores


def _likeliest_beats(scores: np.ndarray, lengths: np.ndarray, leaning: np.ndarray) -> list[int]:
    """The frames of the best chain of beats that covers all frames."""
    frames, tempos = scores.shape
    total = frames + int(lengths[-1]) + 1
    best = np.full((total, tempos), _NEVER)
    came_from = np.full((total, tempos), -1, dtype=np.int16)
    columns = np.arange(tempos)
    steps = np.arange(-_DRIFT_STEPS, _DRIFT_STEPS + 1)
    neighbours = np.clip(columns[:, None] + steps[None, :], 0, tempos - 1)
    prices = _DRIFT_COST * steps.astype(float) ** 2
    prices = np.where(columns[:, None] + steps[None, :] == neighbours, prices[None, :], np.inf)
    for frame in range(int(lengths[0]), total):
        began = frame - lengths
        possible = (began >= 0) & (began < frames)
        if not possible.any():
            continue
        at = columns[possible]
        start = began[possible]
        earlier = best[start[:, None], neighbours[at]] - prices[at]
        choice = earlier.argmax(axis=1)
        value = earlier[np.arange(len(at)), choice]
        # A chain may begin with any beat that starts within the first beat of the tune.
        fresh = np.where(start <= lengths[at], 0.0, _NEVER)
        source = np.where(value > fresh, neighbours[at, choice], -1)
        best[frame, at] = np.maximum(value, fresh) + scores[start, at] + leaning[at]
        came_from[frame, at] = source
    ends = best[frames - 1 :]
    offset, column = np.unravel_index(int(ends.argmax()), ends.shape)
    frame = frames - 1 + int(offset)
    found = [frame]
    while True:
        earlier_column = int(came_from[frame, column])
        frame -= int(lengths[column])
        found.append(frame)
        if earlier_column < 0:
            return found[::-1]
        column = earlier_column


def tune_beats(starts: Iterable[float], *, heard_bpm: float | None = None, chosen_bpm: float | None = None) -> list[float] | None:
    """The beats, in seconds, of a tune whose notes start at ``starts``; ``None`` when they are too few to tell.

    ``heard_bpm`` is what a beat tracker heard in the sound, and only leans the
    choice. ``chosen_bpm`` is what a musician said, and decides it.
    """
    notes = np.unique(np.asarray(sorted(starts), dtype=np.float64))
    if len(notes) < _LEAST_NOTES or not np.all(np.isfinite(notes)):
        return None
    origin = notes[0] - 1.0
    frames = int((notes[-1] - origin + 0.3) / FRAME_SECONDS) + 1
    lengths = np.unique(np.round(60.0 / np.geomspace(_SLOWEST_BPM, _FASTEST_BPM, _TEMPOS) / FRAME_SECONDS).astype(int))
    tempos = 60.0 / (lengths * FRAME_SECONDS)
    leaning = -0.5 * (np.log(tempos / _USUAL_BPM) / _USUAL_SPREAD) ** 2 * _USUAL_WEIGHT
    if chosen_bpm is not None:
        leaning = -0.5 * (np.log(tempos / chosen_bpm) / _CHOSEN_SPREAD) ** 2 * _CHOSEN_WEIGHT
    elif heard_bpm is not None:
        leaning = leaning + _HEARD_WEIGHT * np.exp(-0.5 * (np.log(tempos / heard_bpm) / _HEARD_SPREAD) ** 2)
    # Each beat carries its share of what counts once for the whole tune.
    leaning = leaning * lengths / frames
    found = _likeliest_beats(_beat_scores(notes - origin, frames, lengths, _table()), lengths, leaning)
    beats = [round(origin + frame * FRAME_SECONDS, 4) for frame in found]
    beats = [beat for beat in beats if beat >= 0.0]
    return beats if len(beats) >= _LEAST_BEATS else None


__all__ = ["FRAME_SECONDS", "LENGTHS", "LONGEST", "PLACES", "SHORTEST", "TUNE_BEATS_VERSION", "tune_beats"]
