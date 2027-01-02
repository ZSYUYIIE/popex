"""Soft notes of the accompaniment, which the note model hears but does not trust.

The model reports a note once it is half sure. In a full mix that leaves out a quarter to a third of what
the accompaniment plays, mostly inner notes of chords under a voice and drums. Asked again with a lower
limit it hears half of these, and ten wrong ones for each. :mod:`app.played_notes` judges which were played.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Sequence
from typing import NamedTuple

import numpy as np

from app.struck_notes import Note

#: How the note model is asked a second time.
FAINT_SETTINGS = {"min_hz": 60.0, "max_hz": 2100.0, "onset": 0.25, "frame": 0.2, "min_ms": 60.0}
#: In a full mix many a note is struck clearly and then covered: it needs to sound on less surely than in a stem.
FAINT_IN_A_MIX = {**FAINT_SETTINGS, "frame": 0.15}
#: Marks these notes. They are written like any other, but beat, bars and key are told without them:
#: how much the notes count there was measured when they were not heard. For the chord symbols each counts by its chance.
SOFT_WARNING = "This is a soft note that was heard at a lower limit and is probably played."
#: Closer than this to a note of its pitch it is the same note.
_SAME_SECONDS = 0.08


class SoftNotes(NamedTuple):
    """Soft notes, how likely each is played (:mod:`app.played_notes`) and what each sounds like (:mod:`app.note_tones`).

    ``missed`` are notes that the same chord has in the strikes around one, and how likely they are played in it too
    (:mod:`app.missing_notes`). Some of them are soft or unlikely notes, the others were not heard at all.
    """

    notes: list[Note]
    chances: np.ndarray
    tones: np.ndarray
    missed: Sequence[tuple[Note, float]] = ()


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


__all__ = ["FAINT_IN_A_MIX", "FAINT_SETTINGS", "SOFT_WARNING", "SoftNotes", "among", "not_heard_before"]
