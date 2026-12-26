"""Where a held note of a full mix's tune is really sung or played again.

A tune often repeats a note: two syllables on one pitch, or a figure of a piano. The
note model hears such repeats as one long note, or as pieces it cannot tell from a
voice that wavers. As for the bass (:mod:`app.bass_strikes`), every moment inside a
held note where a new attack is conceivable is weighed by how the harmonics of the
note rise and dip there, what happens beside them, what the note model heard, and
whether the tune starts a note at the same place a beat, half a bar and a bar away.
Decision trees made by ``scripts/train_tune_strikes.py`` decide; see docs/note-model.md.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

from app import bass_strikes
from app.bass_strikes import FIRST_COUNT, SECOND_COUNT, Moment, Note, held_notes, second_signs
from app.small_trees import Trees, load_trees, probabilities

TUNE_STRIKES_VERSION = "tune-strikes-v1"
#: The note is struck again from this chance on.
LEAST_CHANCE = 0.6

_MODEL_PATH = Path(__file__).with_name("models") / f"{TUNE_STRIKES_VERSION}.json"
#: A tune lies higher than a bass and moves faster: shorter windows, and more of the spectrum.
_WINDOWS = {"long": 2_048, "low_bins": 1_000}
_SAME_PLACE = 0.08


def first_signs(
    held: Sequence[tuple[float, float, int, float, list[float]]],
    notes: Sequence[Note],
    activations: Mapping[str, np.ndarray],
    times: np.ndarray,
    audio: np.ndarray,
) -> tuple[list[Moment], np.ndarray]:
    """Every conceivable new attack inside the held notes of a tune, and what is heard there."""
    return bass_strikes.first_signs(held, notes, activations, times, audio, **_WINDOWS)


def struck_tune(
    line: Sequence[Note], notes: Sequence[Note], activations: Mapping[str, np.ndarray], times: np.ndarray, audio: np.ndarray
) -> list[Note]:
    """The tune ``line`` with one note for every strike. ``notes`` are all notes heard in the mix."""
    held = held_notes(line)
    moments, first = first_signs(held, notes, activations, times, audio)
    cuts: dict[int, list[float]] = {}
    if moments:
        model = _model()
        chances = probabilities(model["alone"], first)
        chances = probabilities(model["together"], np.hstack([first, second_signs(held, moments, chances)]))
        for (number, time), chance in zip(moments, chances):
            if chance >= LEAST_CHANCE:
                cuts.setdefault(number, []).append(time)
    ends = {(note[0], note[2]): note[1] for note in line}
    struck = []
    for number, (start, end, midi, strength, joins) in enumerate(held):
        edges = [start, *cuts.get(number, ()), end]
        pieces = [start, *joins]
        for begins, until in zip(edges, edges[1:]):
            # Where the line had a rest before the strike, the rest stays.
            here = max((piece for piece in pieces if piece < until - _SAME_PLACE), default=start)
            struck.append((begins, until if until == end else max(begins + _SAME_PLACE, min(until, ends[here, midi])), midi, strength))
    return sorted(struck)


@lru_cache(maxsize=1)
def _model() -> dict[str, Trees]:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != TUNE_STRIKES_VERSION or saved["features"] != [FIRST_COUNT, SECOND_COUNT]:
        raise RuntimeError("The tune model does not match this version of PopEx.")
    return {look: load_trees(saved[look]) for look in ("alone", "together")}


__all__ = ["LEAST_CHANCE", "TUNE_STRIKES_VERSION", "first_signs", "struck_tune"]
