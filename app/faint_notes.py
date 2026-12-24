"""Soft notes of the accompaniment, which the note model hears but does not trust.

The model reports a note once it is half sure. In a full mix that leaves out a quarter to a third of what
the accompaniment plays, mostly inner notes of chords under a voice and drums. Asked again with a lower
limit it hears half of these, and ten wrong ones for each. So every faint note is judged by the signs of
:mod:`app.struck_notes` and by its tone colour (:mod:`app.note_tones`). Small decision trees weigh them;
``scripts/train_faint_notes.py`` makes them. See docs/struck-notes.md.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from app.note_tones import TONE_COUNT, note_tones
from app.small_trees import Trees, load_trees, probabilities
from app.struck_notes import FEATURE_COUNT as ECHO_COUNT, MIN_NOTES, Note, echo_signs

FAINT_NOTES_VERSION = "faint-notes-v1"
#: How the note model is asked a second time.
FAINT_SETTINGS = {"min_hz": 60.0, "max_hz": 2100.0, "onset": 0.25, "frame": 0.2, "min_ms": 60.0}
#: Marks these notes. They are written like any other, but beat, bars, chords and key are told without them:
#: how much the notes count there was measured when they were not heard.
SOFT_WARNING = "This is a soft note that was heard at a lower limit and is probably played."
#: From this chance on a faint note is written. Four in five of these are played.
PLAYED = 0.5
FEATURE_COUNT = ECHO_COUNT + TONE_COUNT
_MODEL_PATH = Path(__file__).with_name("models") / f"{FAINT_NOTES_VERSION}.json"
#: Closer than this to a note of its pitch it is the same note.
_SAME_SECONDS = 0.08


def not_heard_before(faint: Sequence[Note], notes: Sequence[Note]) -> list[Note]:
    """The faint notes that are not among ``notes``."""
    starts: dict[int, list[float]] = {}
    for start, _end, midi, _strength in sorted(notes):
        starts.setdefault(midi, []).append(start)

    def known(note: Note) -> bool:
        same = starts.get(note[2], [])
        at = bisect_left(same, note[0] - _SAME_SECONDS)
        return at < len(same) and same[at] <= note[0] + _SAME_SECONDS

    return [note for note in faint if not known(note)]


def faint_signs(
    faint: Sequence[Note],
    notes: Sequence[Note],
    struck: Mapping[tuple[float, int], float],
    activations: Mapping[str, np.ndarray],
    times: np.ndarray,
    audio: np.ndarray,
) -> np.ndarray:
    """One row of signs for every faint note among the other ``notes``; ``struck`` knows both."""
    echoes = echo_signs([*notes, *faint], struck, activations, times)[len(notes) :]
    return np.hstack([echoes, note_tones(audio, faint)])


def played_ones(
    faint: Sequence[Note],
    notes: Sequence[Note],
    struck: Mapping[tuple[float, int], float],
    activations: Mapping[str, np.ndarray],
    times: np.ndarray,
    audio: np.ndarray,
) -> list[Note]:
    """The faint notes that are probably played. None when there are too few ``notes`` to compare them with."""
    if len(notes) < MIN_NOTES or not faint:
        return []
    chances = probabilities(_model(), faint_signs(faint, notes, struck, activations, times, audio))
    return [note for note, chance in zip(faint, chances) if chance >= PLAYED]


def among(notes: Sequence[Note], faint: Sequence[Note]) -> list[Note]:
    """Both together. A note that still sounds when a faint one of its pitch begins ends there."""
    begins: dict[int, list[float]] = {}
    for note in sorted(faint):
        begins.setdefault(note[2], []).append(note[0])
    together = list(faint)
    for start, end, midi, strength in notes:
        later = begins.get(midi, [])
        at = bisect_left(later, start + _SAME_SECONDS)
        together.append((start, min(end, later[at]) if at < len(later) else end, midi, strength))
    return sorted(together, key=lambda note: (note[0], note[2]))


@lru_cache(maxsize=1)
def _model() -> Trees:
    saved = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != FAINT_NOTES_VERSION or saved["features"] != FEATURE_COUNT:
        raise RuntimeError("The model of faint notes does not match this version of PopEx.")
    return load_trees(saved["mix"])


__all__ = ["FAINT_NOTES_VERSION", "FAINT_SETTINGS", "PLAYED", "SOFT_WARNING", "among", "faint_signs", "not_heard_before", "played_ones"]
