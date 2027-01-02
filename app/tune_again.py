"""Another look at the tune of a full mix, by trees that know more music than pop.

The trees of :mod:`app.melody_line` and :mod:`app.tune_repeats` learned from pop and art songs, where a voice or a lead
instrument stands out. In samba, punk, metal or drum and bass they leave many notes of the tune to the chords. The trees
here learned from pieces in many styles too. They are told what the others found, which notes the bass has, and everything
the others knew, and look twice: at each note by itself, and at how it fits the notes that look like the tune. Both
opinions count, this one more. Made by ``scripts/train_tune_again.py``; see docs/melody-line.md.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

from app.melody_line import Note, first_tune_signs, second_tune_signs, tune_chances
from app.small_trees import Trees, load_trees, probabilities
from app.tune_repeats import chances_with_repeats

TUNE_AGAIN_VERSION = "tune-again-v1"
_MODEL_PATH = Path(__file__).with_name("models") / f"{TUNE_AGAIN_VERSION}.json"
#: How much this look counts beside the ones before, in log odds. Alone it finds a little more in other styles, and less in pop.
_WEIGHT = 0.65
#: As in :mod:`app.tune_repeats`, for these chances: for most music, and over a walking bass.
LENIENCE, SWING_LENIENCE = 0.5, 1.5


def signs_alone(
    notes: Sequence[Note], candidates: Sequence[int], struck: Mapping[tuple[float, int], float], tones: np.ndarray, floor: int,
    played: np.ndarray, sure: int, bass: Collection[int],
) -> tuple[np.ndarray, np.ndarray]:
    """What is known of each candidate by itself, and how likely the looks before find it the tune.

    The arguments are those of :func:`app.melody_line.first_tune_signs`, and the notes that the ``bass`` has.
    """
    first = first_tune_signs(notes, candidates, struck, tones, floor, played, sure)
    chances = tune_chances(notes, candidates, struck, tones, floor, played, sure)
    before = chances_with_repeats(notes, candidates, chances)
    low = np.isin(np.asarray(candidates), list(bass)).astype(float)
    return np.hstack([first, _log_odds(chances)[:, None], _log_odds(before)[:, None], low[:, None]]), before


def signs_together(
    notes: Sequence[Note], candidates: Sequence[int], tones: np.ndarray, alone: np.ndarray, chances: np.ndarray
) -> np.ndarray:
    """:func:`signs_alone`, and how each candidate fits those that look like the tune."""
    return np.hstack([second_tune_signs(notes, candidates, tones, alone, chances), chances[:, None]])


def tune_chances_again(
    notes: Sequence[Note], candidates: Sequence[int], struck: Mapping[tuple[float, int], float], tones: np.ndarray, floor: int,
    played: np.ndarray, sure: int, bass: Collection[int],
) -> np.ndarray:
    """How likely each candidate is to belong to the tune, by all looks together."""
    model = _model()
    alone, before = signs_alone(notes, candidates, struck, tones, floor, played, sure, bass)
    chances = probabilities(model["alone"], alone)
    chances = probabilities(model["together"], signs_together(notes, candidates, tones, alone, chances))
    return 1 / (1 + np.exp(-_WEIGHT * _log_odds(chances) - (1 - _WEIGHT) * _log_odds(before)))


def _log_odds(chances: np.ndarray) -> np.ndarray:
    kept = np.clip(chances, 1e-4, 1 - 1e-4)
    return np.log(kept / (1 - kept))


@lru_cache(maxsize=1)
def _model() -> dict[str, Trees]:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != TUNE_AGAIN_VERSION:
        raise RuntimeError("The model of the further look at the tune does not match this version of PopEx.")
    return {look: load_trees(saved[look]) for look in ("alone", "together")}


__all__ = ["LENIENCE", "SWING_LENIENCE", "TUNE_AGAIN_VERSION", "signs_alone", "signs_together", "tune_chances_again"]
