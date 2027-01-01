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

from app.melody_line import CONTEXT_COUNT, FEATURE_COUNT, MIN_CANDIDATES, Note, first_signs, likeliest_line, second_signs
from app.small_trees import Trees, load_trees, probabilities

BASS_LINE_VERSION = "bass-line-v3"
#: The bass is looked for among notes up to E3 that last 60 ms.
HIGHEST_MIDI, SHORTEST_SECONDS = 52, 0.060
#: A note may be this much less likely than not, in log odds, where nothing likelier sounds.
_LENIENCE = 0.6
_MODEL_PATH = Path(__file__).with_name("models") / f"{BASS_LINE_VERSION}.json"
#: A bass walks when so many of its steps are a beat or two long, for a beat between these seconds, and so many lead to another
#: note. 18 made-up swing pieces have 0.59 and 0.80 at least; of 71 others none reaches both.
_WALK_REGULAR, _WALK_MOVING, _WALK_BEATS = 0.55, 0.78, (0.25, 0.65)
_WALK_LEAST_NOTES, _WALK_NOTES_A_SECOND = 32, 1.2


def bass_candidates(notes: Sequence[Note]) -> list[int]:
    """The notes of a mix that may be the bass."""
    return [
        index for index, (start, end, midi, _strength) in enumerate(notes)
        if midi <= HIGHEST_MIDI and end - start >= SHORTEST_SECONDS
    ]


def likeliest_bass(notes: Sequence[Note], struck: Mapping[tuple[float, int], float], tones: np.ndarray) -> list[int] | None:
    """The notes that are together the likeliest bass, in time order, or ``None`` when too few are heard to compare."""
    candidates = bass_candidates(notes)
    if len(candidates) < MIN_CANDIDATES:
        return None
    model = _model()
    signs = first_signs(notes, candidates, struck, tones, 0)
    chances = probabilities(model["alone"], signs)
    chances = probabilities(model["together"], second_signs(notes, candidates, tones, signs, chances))
    return likeliest_line(notes, candidates, chances, lenience=_LENIENCE)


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


__all__ = ["BASS_LINE_VERSION", "bass_candidates", "is_walking", "likeliest_bass"]
