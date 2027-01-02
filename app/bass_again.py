"""A third look at the bass of a full mix: where the same bass is played elsewhere, and what is only heard softly.

The trees of :mod:`app.bass_line` judge a low note by its sound and by the notes around it. A bass also keeps to a
pattern. What it plays in one bar comes again a bar or two later, at the same place and often on another root, and it
returns to the same few pitches. So a note that is hard to hear under a kick drum can be known from its place in the
pattern, and an echo by standing at none. This look knows that, how likely a note is played at all
(:mod:`app.played_notes`), and the first two looks. It may also take notes that the note model heard too softly to
trust (:mod:`app.faint_notes`). Trees made by ``scripts/train_bass_again.py`` decide, first by themselves and then
twice with what the song looks like by then; see docs/note-model.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

from app.melody_line import ALONG_COUNT, FEATURE_COUNT, PLACE_COUNT, Note, neighbour_signs, signs_along
from app.small_trees import Trees, load_trees, probabilities

BASS_AGAIN_VERSION = "bass-again-v1"
_MODEL_PATH = Path(__file__).with_name("models") / f"{BASS_AGAIN_VERSION}.json"
#: A pattern comes again after 0.8 to 5.2 seconds: a bar, or two or half a one.
_FRAMES, _SHORTEST, _LONGEST = 50, 40, 260
_TIMES, _NEAR_SECONDS = (-2, -1, 1, 2), 0.06
_BLOCK = 256  # notes compared with all others at a time
PATTERN_COUNT = 2 * len(_TIMES) + 1
#: The signs of a note by itself: its sound, how likely it is played, what the first two looks say and whether it is soft.
ALONE_COUNT = FEATURE_COUNT + 3
TOGETHER_COUNT = ALONE_COUNT + PLACE_COUNT + ALONG_COUNT + PATTERN_COUNT + 1


def pattern_seconds(starts: np.ndarray, chances: np.ndarray) -> float:
    """After how long the likely bass notes come again best."""
    beats = np.zeros(int(starts.max() * _FRAMES) + 3)
    np.add.at(beats, (starts * _FRAMES).astype(int), chances)
    beats = np.convolve(beats, (0.5, 1.0, 0.5), "same")
    beats -= beats.mean()
    lags = range(_SHORTEST, _LONGEST)
    alike = [(beats[:-lag] * beats[lag:]).mean() if lag < len(beats) - 2 * _FRAMES else -1.0 for lag in lags]
    return lags[int(np.argmax(alike))] / _FRAMES


def pattern_signs(notes: Sequence[Note], candidates: Sequence[int], chances: np.ndarray) -> np.ndarray:
    """The likeliest bass note at the same place of the pattern before and after, and the same pitch there."""
    starts, _ends, pitch, _strength = np.array([notes[index] for index in candidates], dtype=float).T
    again = pattern_seconds(starts, chances)
    rows = np.empty((len(candidates), PATTERN_COUNT))
    for first in range(0, len(candidates), _BLOCK):
        part = slice(first, first + _BLOCK)
        same = pitch == pitch[part, None]
        for column, times in enumerate(_TIMES):
            there = (np.abs(starts - starts[part, None] - times * again) < _NEAR_SECONDS) * chances
            rows[part, column] = there.max(axis=1)
            rows[part, len(_TIMES) + column] = (there * same).max(axis=1)
    rows[:, -1] = rows[:, : len(_TIMES)].mean(axis=1)
    return rows


def signs_alone(first: np.ndarray, before: np.ndarray, played: np.ndarray, soft: np.ndarray) -> np.ndarray:
    """:func:`app.melody_line.first_signs` of each candidate, and what is known of it ``before`` this look."""
    return np.hstack([first, played[:, None], before[:, None], soft[:, None]])


def signs_together(notes: Sequence[Note], candidates: Sequence[int], alone: np.ndarray, chances: np.ndarray) -> np.ndarray:
    """:func:`signs_alone`, and how each candidate fits the notes that look like the bass."""
    return np.hstack([
        alone, neighbour_signs(notes, candidates, chances), signs_along(notes, candidates, chances),
        pattern_signs(notes, candidates, chances), chances[:, None],
    ])


def bass_chances(
    notes: Sequence[Note], candidates: Sequence[int], first: np.ndarray, before: np.ndarray, played: np.ndarray, soft: np.ndarray
) -> np.ndarray:
    """How likely each candidate is the bass; the last four have a row or value for every candidate."""
    model = _model()
    alone = signs_alone(first, before, played, soft)
    chances = by_itself = probabilities(model["alone"], alone)
    for _look in range(2):
        chances = probabilities(model["together"], signs_together(notes, candidates, alone, chances))
    # Where little of a bass is heard, the later looks talk each other out of it. So the first one counts as much.
    return 1 / (1 + np.exp(-(_log_odds(by_itself) + _log_odds(chances)) / 2))


def _log_odds(chances: np.ndarray) -> np.ndarray:
    kept = np.clip(chances, 1e-4, 1 - 1e-4)
    return np.log(kept / (1 - kept))


@lru_cache(maxsize=1)
def _model() -> dict[str, Trees]:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != BASS_AGAIN_VERSION or saved["features"] != [ALONE_COUNT, TOGETHER_COUNT]:
        raise RuntimeError("The model of the third look at the bass does not match this version of PopEx.")
    return {look: load_trees(saved[look]) for look in ("alone", "together")}


__all__ = ["BASS_AGAIN_VERSION", "bass_chances", "pattern_seconds", "pattern_signs", "signs_alone", "signs_together"]
