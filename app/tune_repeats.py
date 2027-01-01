"""What the tune was at the other places where the same music is played.

:mod:`app.melody_line` judges each note by its sound and by the notes around it. Where a singer is covered for a
moment, or the piano plays louder for a bar, that is not enough. But most songs play their verse and their chorus more
than once, and what is hidden in one is often plain in the next. So this looks for the passages that sound alike and
asks for every note: does the same pitch stand at the same place there, did it look like the tune, or did another one?

The places are compared by the clock, as the tune is chosen before the beats are known. A repeat that is played a little
faster or slower still fits for the few seconds that are compared. Small decision trees weigh the answers together with
the chance the note had. A song that repeats nothing keeps its chances nearly as they were.

The trees are made by ``scripts/train_tune_repeats.py``; see docs/melody-line.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

from app.small_trees import Trees, load_trees, probabilities

TUNE_REPEATS_VERSION = "tune-repeats-v1"
Note = tuple[float, float, int, float]  # start, end, MIDI note, strength

_MODEL_PATH = Path(__file__).with_name("models") / f"{TUNE_REPEATS_VERSION}.json"
_STEP_SECONDS = 0.1
#: So much music before and after a moment is compared, and a repeat lies at least so far away.
_AROUND_SECONDS, _APART_SECONDS = 2.5, 2.0
#: At most so many repeats count for a moment, each this far from the next, if they are at least this alike (0 to 1).
MOST_REPEATS = 4
_LAG_STEPS = 10
_LEAST_ALIKE = 0.5
#: A note of a repeat is at the same place when it starts within this time; the first is for those who play exactly.
_NEAR_SECONDS = (0.06, 0.13)
#: How much more a repeat counts the more alike it is.
_ALIKE_POWER = 6
SIGN_COUNT = 17
#: What a note less likely than not still gains when the line is chosen, in log odds; see :mod:`app.melody_line`. These
#: chances are truer than those of the first two looks, so they need less help.
LENIENCE = 0.5
#: The same over a walking bass. The trees learned from pop songs and give the quick tunes of swing too little chance.
SWING_LENIENCE = 2.2
#: There, how likely a note is played at all counts this much beside what it looks like.
SWING_PLAYED_WEIGHT = 0.45
#: The same under loud guitars, where also the chance that a note is played counts; see :func:`also_played`.
COVERED_LENIENCE = 1.5


def also_played(chances: np.ndarray, played: np.ndarray, weight: float = 1.0) -> np.ndarray:
    """How likely each note is the tune, when how likely it is played at all also counts, with this ``weight``.

    The trees learned from songs whose tune stands out. Under loud guitars and in swing it does not, and they give it too little. A
    note that was ruled out stays out.
    """
    odds = _log_odds(chances) + weight * _log_odds(played)
    return np.where(chances <= 0, 0.0, 1 / (1 + np.exp(-odds)))


def _log_odds(chances: np.ndarray) -> np.ndarray:
    kept = np.clip(chances, 1e-4, 1 - 1e-4)
    return np.log(kept / (1 - kept))


def find_places(starts: np.ndarray, ends: np.ndarray, pitches: np.ndarray, chances: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For every tenth of a second the lags, in tenths of a second, at which the music is most alike, and how alike it is.

    Both have a column for each of the :data:`MOST_REPEATS`, the most alike first; a repeat that is missing has a
    likeness of 0. The pitches are compared without octaves for all notes, and as they are for the likely tune.
    """
    count = int(ends.max() / _STEP_SECONDS) + 2
    of_pitch = {pitch: column for column, pitch in enumerate(np.unique(pitches))}
    chords, tune = np.zeros((count, 12), dtype=np.float32), np.zeros((count, len(of_pitch)), dtype=np.float32)
    first = np.round(starts / _STEP_SECONDS).astype(int)
    after = np.maximum(first + 1, np.round(ends / _STEP_SECONDS).astype(int))
    for start, end, pitch, chance in zip(first, after, pitches, chances):
        chords[start:end, int(pitch) % 12] += 1
        tune[start:end, of_pitch[pitch]] += chance
    whole = [part / (np.linalg.norm(part, axis=1, keepdims=True) + 1e-3) for part in (np.sqrt(chords), tune)]
    silent = [~part.any(axis=1, keepdims=True) for part in whole]  # rests at the same places are alike too
    sound = np.hstack([*whole, *silent]).astype(np.float32) * np.float32(np.sqrt(0.5))

    around = round(_AROUND_SECONDS / _STEP_SECONDS)
    columns = 2 * (count // _LAG_STEPS + 1)
    best, lags = np.zeros((count, columns), dtype=np.float32), np.zeros((count, columns), dtype=np.int32)
    here = np.arange(count)
    for lag in range(round(_APART_SECONDS / _STEP_SECONDS) + 1, count):
        along = np.concatenate([[0.0], np.cumsum(np.einsum("ij,ij->i", sound[:-lag], sound[lag:]), dtype=float)])
        pairs = count - lag
        low, high = np.maximum(0, here[:pairs] - around), np.minimum(pairs, here[:pairs] + around + 1)
        # Where the song begins or ends inside the passage, what is missing counts as different.
        alike = (along[high] - along[low]) / (2 * around + 1)
        for rows, aside in ((slice(0, pairs), lag), (slice(lag, count), -lag)):
            column = columns // 2 + aside // _LAG_STEPS
            better = alike > best[rows, column]
            best[rows, column][better] = alike[better]
            lags[rows, column][better] = aside
    found, likeness = np.zeros((count, MOST_REPEATS), dtype=int), np.zeros((count, MOST_REPEATS))
    for place in range(MOST_REPEATS):
        column = best.argmax(axis=1)
        likeness[:, place], found[:, place] = best[here, column], lags[here, column]
        for near in (-1, 0, 1):
            best[here, np.clip(column + near, 0, columns - 1)] = 0.0
    likeness[likeness < _LEAST_ALIKE] = 0.0
    return found, likeness


def repeat_signs(notes: Sequence[Note], candidates: Sequence[int], chances: np.ndarray) -> np.ndarray:
    """What each candidate was at the places where the same music is played."""
    starts, ends, pitches, _strength = np.array([notes[index] for index in candidates], dtype=float).T
    chances = np.asarray(chances, dtype=float)
    lags, likeness = find_places(starts, ends, pitches, chances)
    order = np.argsort(starts, kind="stable")
    in_order = starts[order]
    rows = np.zeros((len(candidates), SIGN_COUNT))
    sure = np.clip(chances, 1e-4, 1 - 1e-4)
    rows[:, 0] = np.log(sure / (1 - sure))
    rows[:, 1:3] = _here(starts, pitches, chances, order, in_order)
    for note, row in enumerate(rows):
        moment = min(len(lags) - 1, round(starts[note] / _STEP_SECONDS))
        alike = likeness[moment]
        repeats = int((alike > 0).sum())
        if not repeats:
            continue
        weights = alike[:repeats] ** _ALIKE_POWER
        there = np.zeros((repeats, 2, 3))  # by how near: the chance of the same pitch, that of another, and whether it is heard
        for number in range(repeats):
            at = starts[note] + lags[moment, number] * _STEP_SECONDS
            for column, near in enumerate(_NEAR_SECONDS):
                others = order[np.searchsorted(in_order, at - near) : np.searchsorted(in_order, at + near)]
                same = pitches[others] == pitches[note]
                there[number, column] = chances[others[same]].max(initial=0.0), chances[others[~same]].max(initial=0.0), same.any()
        usual = np.tensordot(weights / weights.sum(), there, axes=1)
        row[3:9] = usual.ravel()
        row[9:12] = there[0, 1]
        row[12:14] = there[:, 1, 0].max(), there[:, 1, 1].max()
        row[14:17] = alike[0], repeats, weights.sum()
    return rows


def _here(starts: np.ndarray, pitches: np.ndarray, chances: np.ndarray, order: np.ndarray, in_order: np.ndarray) -> np.ndarray:
    """The likeliest other note that starts with each one, and how far away it is."""
    found = np.zeros((len(starts), 2))
    low, high = (np.searchsorted(in_order, starts + aside) for aside in (-_NEAR_SECONDS[0], _NEAR_SECONDS[0]))
    for note in range(len(starts)):
        others = order[low[note] : high[note]]
        others = others[others != note]
        if len(others):
            rival = others[np.argmax(chances[others])]
            found[note] = chances[rival], np.clip(pitches[rival] - pitches[note], -24, 24)
    return found


def chances_with_repeats(notes: Sequence[Note], candidates: Sequence[int], chances: np.ndarray) -> np.ndarray:
    """How likely each candidate is the tune, when what it was at the same place elsewhere counts too."""
    return probabilities(_model(), repeat_signs(notes, candidates, chances))


@lru_cache(maxsize=1)
def _model() -> Trees:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != TUNE_REPEATS_VERSION or saved["features"] != SIGN_COUNT:
        raise RuntimeError("The model of repeated tunes does not match this version of PopEx.")
    return load_trees(saved)


__all__ = [
    "COVERED_LENIENCE", "LENIENCE", "MOST_REPEATS", "SIGN_COUNT", "SWING_LENIENCE", "SWING_PLAYED_WEIGHT",
    "TUNE_REPEATS_VERSION",
    "also_played", "chances_with_repeats", "find_places", "repeat_signs",
]
