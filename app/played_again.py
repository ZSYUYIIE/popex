"""A second opinion on which notes of an accompaniment are played, once the tune and the bass are known.

:mod:`app.played_notes` judges every note of a mix before anything is known of the music, and it learned from pop and art
songs. In other styles a third of what it kept was played by nobody, mostly an octave or a twelfth above a real note, and
it left out as many real ones. Here the notes that are neither tune nor bass are judged once more: by how they lie to the
tune and the bass, by what else sounds with them, and by how much of the music around them has the same pitch. Trees made
by ``scripts/train_played_again.py`` decide, and the first opinion counts a little too. See docs/struck-notes.md.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

from app.melody_line import Note, first_tune_signs
from app.small_trees import Trees, load_trees, probabilities

PLAYED_AGAIN_VERSION = "played-again-v1"
_MODEL_PATH = Path(__file__).with_name("models") / f"{PLAYED_AGAIN_VERSION}.json"
#: How much this opinion counts beside the first one, in log odds.
_WEIGHT = 0.8
#: A note of the tune or the bass is at least this likely played.
_IN_A_LINE = 0.9
_TOGETHER_SECONDS, _WITH_A_LINE, _FAR_SECONDS, _AROUND_SECONDS = 0.05, 0.08, 0.3, 4.0
_NO_NOTE, _NONE_BESIDE = 99.0, 9.0
_STEPS = (-12, -19, -24, 12, 24)
OWN_COUNT = 24


def signs_beside_the_lines(
    notes: Sequence[Note], sure: int, played: np.ndarray, tune: Collection[int], bass: Collection[int]
) -> np.ndarray:
    """What is known of every note, given which are the ``tune`` and the ``bass``.

    ``played`` says how likely each is played by the first opinion; those after the first ``sure`` ones were heard softly.
    """
    start, end, pitch, strength = np.array(notes, dtype=float).T
    line = np.zeros(len(notes))
    line[list(tune)], line[list(bass)] = 1, 2
    likely = np.where(line > 0, np.maximum(played, _IN_A_LINE), played)
    rows = np.empty((len(notes), OWN_COUNT))
    rows[:, 0], rows[:, 1], rows[:, 2] = line, played, np.arange(len(notes)) >= sure
    rows[:, 3], rows[:, 4], rows[:, 5] = pitch, end - start, strength
    for column, voice in ((6, tune), (9, bass)):
        rows[:, column : column + 3] = _beside(start, end, pitch, np.array(sorted(voice, key=lambda index: start[index]), dtype=int))
    order = np.argsort(start, kind="stable")
    times = start[order]
    first, last = (np.searchsorted(times, start + aside, side) for aside, side in ((-_AROUND_SECONDS, "left"), (_AROUND_SECONDS, "right")))
    for index, row in enumerate(rows):
        around = order[first[index] : last[index]]
        away, steps, chances = np.abs(start[around] - start[index]), pitch[around] - pitch[index], likely[around]
        together = (away < _TOGETHER_SECONDS) & (around != index)
        same, alike, everything = steps == 0, steps % 12 == 0, max(1.0, chances.sum())
        row[12], row[13] = chances[together].sum(), chances[together & alike].sum()
        row[14], row[15] = 12 * chances[same].sum() / everything, 12 * chances[alike].sum() / everything
        row[16:21] = [(chances * (together & (steps == step))).max() for step in _STEPS]
        elsewhere = same & (away > _TOGETHER_SECONDS)
        row[21], row[22] = chances[elsewhere].mean() if elsewhere.any() else 0.0, elsewhere.sum()
        row[23] = strength[index] / max(1e-3, strength[around][together].max()) if together.any() else _NONE_BESIDE
    return rows


def _beside(start: np.ndarray, end: np.ndarray, pitch: np.ndarray, voice: np.ndarray) -> np.ndarray:
    """How far the nearest start of a voice is, and how far above its note each lies: of one struck with it, and of one held."""
    rows = np.full((len(start), 3), _NO_NOTE)
    rows[:, 0] = _FAR_SECONDS
    if not len(voice):
        return rows
    after = np.searchsorted(start[voice], start)
    before, behind = np.clip(after - 1, 0, None), np.clip(after, None, len(voice) - 1)
    nearest = np.where(np.abs(start[voice[before]] - start) <= np.abs(start[voice[behind]] - start), before, behind)
    away = np.abs(start[voice[nearest]] - start)
    rows[:, 0] = np.minimum(away, _FAR_SECONDS)
    rows[:, 1] = np.where(away < _WITH_A_LINE, pitch - pitch[voice[nearest]], _NO_NOTE)
    earlier = np.searchsorted(start[voice], start - _TOGETHER_SECONDS) - 1  # a line has one note at a time
    held = (earlier >= 0) & (end[voice[np.clip(earlier, 0, None)]] > start)
    rows[:, 2] = np.where(held, pitch - pitch[voice[np.clip(earlier, 0, None)]], _NO_NOTE)
    return rows


def all_signs(
    notes: Sequence[Note], sure: int, played: np.ndarray, tune: Collection[int], bass: Collection[int],
    candidates: Sequence[int], looks: np.ndarray,
) -> np.ndarray:
    """:func:`signs_beside_the_lines` and, for ``candidates``, how they ``looks`` as a tune; the others are marked with -1."""
    known = np.full((len(notes), looks.shape[1]), -1.0)
    known[list(candidates)] = looks
    return np.hstack([signs_beside_the_lines(notes, sure, played, tune, bass), known])


def played_again(
    notes: Sequence[Note], sure: int, played: np.ndarray, tune: Collection[int], bass: Collection[int],
    candidates: Sequence[int], struck: Mapping[tuple[float, int], float], tones: np.ndarray, floor: int,
) -> np.ndarray:
    """How likely each note is played by both opinions. Notes of the tune and the bass keep what they had.

    ``candidates``, ``struck``, ``tones`` and ``floor`` are those of :func:`app.melody_line.first_tune_signs`.
    """
    looks = first_tune_signs(notes, candidates, struck, tones, floor, played, sure)
    again = probabilities(_model(), all_signs(notes, sure, played, tune, bass, candidates, looks))
    both = 1 / (1 + np.exp(-_WEIGHT * _log_odds(again) - (1 - _WEIGHT) * _log_odds(played)))
    both[[*tune, *bass]] = played[[*tune, *bass]]
    return both


def _log_odds(chances: np.ndarray) -> np.ndarray:
    kept = np.clip(chances, 1e-4, 1 - 1e-4)
    return np.log(kept / (1 - kept))


@lru_cache(maxsize=1)
def _model() -> Trees:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != PLAYED_AGAIN_VERSION:
        raise RuntimeError("The model of the second opinion on played notes does not match this version of PopEx.")
    return load_trees(saved)


__all__ = ["OWN_COUNT", "PLAYED_AGAIN_VERSION", "all_signs", "played_again", "signs_beside_the_lines"]
