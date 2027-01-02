"""Which low notes of a full mix are the bass.

The lowest note is a fair guess, but a kick drum, a tom or the undertone of a chord often sounds below the
bass, and what is short or an octave above another note was not looked at. The signs that tell the tune
(:mod:`app.melody_line`) tell the bass as well: how loud, long and sharply struck a note is, what sounds with
it, its tone, and how it fits the notes around it. Two sets of small decision trees of their own weigh them,
and the likeliest line of single notes is the bass. ``scripts/train_bass_line.py`` makes the trees; see
docs/note-model.md.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

import numpy as np

from app.bass_again import bass_chances
from app.melody_line import CONTEXT_COUNT, FEATURE_COUNT, MIN_CANDIDATES, Note, first_signs, likeliest_line, second_signs
from app.small_trees import Trees, load_trees, probabilities

BASS_LINE_VERSION = "bass-line-v3"
#: The bass is looked for among notes up to E3 that last 60 ms.
HIGHEST_MIDI, SHORTEST_SECONDS = 52, 0.060
#: A note may be this much less likely than not, in log odds, where nothing likelier sounds.
_LENIENCE = 0.6
#: The same after the third look.
_AGAIN_LENIENCE = 1.0
#: The trees learned from pop songs and are unsure of other basses. How likely a note is played at all (:mod:`app.played_notes`)
#: then tells it from the echoes around it: so much its log odds count beside theirs, and so lenient the line is with them.
_PLAYED_WEIGHT, _PLAYED_LENIENCE = 0.8, 1.5
#: The left hand of a piano is played as surely. So nothing is added inside a bass note of this chance, for so much of its length.
_HELD_CHANCE, _HELD_SHARE = 0.7, 0.85
_MODEL_PATH = Path(__file__).with_name("models") / f"{BASS_LINE_VERSION}.json"
#: A bass walks when so many of its steps are a beat or two long, for a beat between these seconds, and so many lead to another
#: note. 18 made-up swing pieces have 0.55 and 0.85 at least. Of 73 others, the quick basses that move as much are those
#: of fusion, and they have 0.36 of the first at most.
_WALK_REGULAR, _WALK_MOVING, _WALK_BEATS = 0.45, 0.78, (0.25, 0.65)
#: The swing pieces have 1.8 notes a second at least, a pop song that fits the rest 1.2.
_WALK_LEAST_NOTES, _WALK_NOTES_A_SECOND = 32, 1.5


def bass_candidates(notes: Sequence[Note]) -> list[int]:
    """The notes of a mix that may be the bass."""
    return [
        index for index, (start, end, midi, _strength) in enumerate(notes)
        if midi <= HIGHEST_MIDI and end - start >= SHORTEST_SECONDS
    ]


def likeliest_bass(
    notes: Sequence[Note], struck: Mapping[tuple[float, int], float], tones: np.ndarray,
    played: Mapping[tuple[float, int], float] | None = None, sure: int | None = None,
    belongs: dict[tuple[float, int], float] | None = None,
) -> list[int] | None:
    """The notes that are together the likeliest bass, in time order, or ``None`` when too few are heard to compare.

    ``played`` says how likely each note is no echo of another. Where it does, and ``sure`` says that only so many of the
    first notes were heard for sure and the others softly, the trees of :mod:`app.bass_again` have the last word, and how
    likely they find each note of the line to be the bass is written into ``belongs``.
    """
    candidates = bass_candidates(notes)
    if len(candidates) < MIN_CANDIDATES:
        return None
    signs, chances = two_looks(notes, candidates, struck, tones)
    if played and sure is not None:
        likely = np.array([played.get((notes[index][0], notes[index][2]), 1.0) for index in candidates])
        chances = bass_chances(notes, candidates, signs, chances, likely, np.array(candidates) >= sure)
        line = likeliest_line(notes, candidates, chances, lenience=_AGAIN_LENIENCE)
        if belongs is not None:
            of_note = dict(zip(candidates, chances))
            belongs.update({(notes[index][0], notes[index][2]): float(of_note[index]) for index in line})
        return line
    line = likeliest_line(notes, candidates, chances, lenience=_LENIENCE)
    if not played:
        return line
    kept = _outside_held_notes(notes, candidates, chances, set(line))
    sure = np.array([played.get((notes[index][0], notes[index][2]), 1.0) for index in candidates])
    odds = (_log_odds(chances) + _PLAYED_WEIGHT * _log_odds(sure))[kept]
    return likeliest_line(
        notes, [index for index, keep in zip(candidates, kept) if keep], 1 / (1 + np.exp(-odds)), lenience=_PLAYED_LENIENCE
    )


def two_looks(
    notes: Sequence[Note], candidates: Sequence[int], struck: Mapping[tuple[float, int], float], tones: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """What is known of each candidate by itself, and how likely the trees of this module find it the bass."""
    model = _model()
    signs = first_signs(notes, candidates, struck, tones, 0)
    chances = probabilities(model["alone"], signs)
    return signs, probabilities(model["together"], second_signs(notes, candidates, tones, signs, chances))


def _outside_held_notes(notes: Sequence[Note], candidates: Sequence[int], chances: np.ndarray, line: set[int]) -> np.ndarray:
    """Which candidates are in the line or start while none of its sure notes is held."""
    starts = np.array([notes[index][0] for index in candidates])
    kept = np.ones(len(candidates), bool)
    for index, chance in zip(candidates, chances):
        if index in line and chance >= _HELD_CHANCE:
            start, end = notes[index][:2]
            kept &= ~((starts > start) & (starts < start + _HELD_SHARE * (end - start)))
    return kept | np.array([index in line for index in candidates])


def _log_odds(chances: np.ndarray) -> np.ndarray:
    kept = np.clip(chances, 1e-4, 1 - 1e-4)
    return np.log(kept / (1 - kept))


@lru_cache(maxsize=1)
def _model() -> dict[str, Trees]:
    saved: dict[str, Any] = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != BASS_LINE_VERSION or saved["features"] != [FEATURE_COUNT, FEATURE_COUNT + CONTEXT_COUNT]:
        raise RuntimeError("The bass model does not match this version of PopEx.")
    return {look: load_trees(saved[look]) for look in ("alone", "together")}


def is_walking(notes: Sequence[Note]) -> bool:
    """Whether a bass walks as in swing: one note on every beat, and nearly always another one."""
    line = sorted(notes)
    if len(line) < _WALK_LEAST_NOTES or len(line) < _WALK_NOTES_A_SECOND * (line[-1][0] - line[0][0]):
        return False
    if np.mean([a[2] != b[2] for a, b in zip(line, line[1:])]) < _WALK_MOVING:
        return False
    steps = np.diff([note[0] for note in line])
    for beat in np.arange(*_WALK_BEATS, 0.01):
        beats = np.round(steps / beat)
        # A note here and there is not heard, so two beats may lie between its neighbours.
        regular = (beats >= 1) & (beats <= 2) & (np.abs(steps - beats * beat) < 0.15 * beat)
        if regular.mean() >= _WALK_REGULAR and np.mean(beats[regular] == 1) >= 0.5:
            return True
    return False


__all__ = ["BASS_LINE_VERSION", "bass_candidates", "is_walking", "likeliest_bass", "two_looks"]
