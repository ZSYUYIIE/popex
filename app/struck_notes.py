"""Which chord notes are really struck, and which are echoes of others.

The note model hears a mix, or the stem of an accompaniment, as one instrument. A drum hit or a chord makes it
report a long note a second time while it is still sounding, and a loud low note
makes it report its overtones as notes of their own. In a song with a band, half
of what is left beside the tune and the bass is of this kind, and a third or more of
a separated accompaniment, which also holds faint remains of the other stems.

An echo shows: the model's onset is weak or there is no dip before it, a stronger
note sounds an octave, a twelfth or two octaves below, or many other notes start
at the same moment. Small decision trees weigh these signs, one set for a mix and one for a stem. They are made by
``scripts/train_struck_notes.py``; see docs/struck-notes.md.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from app.small_trees import Trees, load_trees, probabilities

STRUCK_NOTES_VERSION = "struck-notes-v2"
#: What the notes were heard in: a whole mix, or the separated accompaniment.
SOUNDS = ("mix", "stem")
Note = tuple[float, float, int, float]  # start, end, MIDI note, strength

_MODEL_PATH = Path(__file__).with_name("models") / f"{STRUCK_NOTES_VERSION}.json"
#: A note less likely than this is an echo. A real note lost costs more than an echo kept.
LEAST_CHANCE = 0.4
#: Fewer notes than this say too little about how loud the usual note is.
MIN_NOTES = 24
#: The overtones of a note, in semitones above it.
_OVERTONES = (12, 19, 24, 28, 31, 34, 36)
_TOGETHER_SECONDS = 0.035
_SOUNDS_SECONDS = 0.05
_FAR, _SHORTLY = 4.0, 2.0
FEATURE_COUNT = 41
_LOWEST_MIDI = 21


def _signs_among_notes(notes: Sequence[Note], struck: Mapping[tuple[float, int], float]) -> np.ndarray:
    """What the other notes say: the last of the same pitch, those starting together, those it may be an overtone of."""
    starts, ends, pitch, strength = np.array(notes, dtype=float).T
    midi = pitch.astype(int)
    onset = np.array([struck.get((note[0], note[2]), 0.5) for note in notes])
    order = np.argsort(starts, kind="stable")
    in_order = starts[order]
    usual, usual_onset = float(np.median(strength)), float(np.median(onset))
    of_pitch: dict[int, list[int]] = {}
    place: dict[int, int] = {}
    for index in order:
        same = of_pitch.setdefault(int(midi[index]), [])
        place[int(index)] = len(same)
        same.append(int(index))
    start_times = {key: [starts[index] for index in same] for key, same in of_pitch.items()}

    def sounding(key: int, note: int) -> int | None:
        """The note of another pitch that sounds when this one starts."""
        last = bisect_right(start_times.get(key, ()), starts[note] + _SOUNDS_SECONDS) - 1
        if last < 0:
            return None
        other = of_pitch[key][last]
        return other if other != note and ends[other] > starts[note] + 0.02 else None

    rows = np.empty((len(notes), 30))
    for note in range(len(notes)):
        same = of_pitch[int(midi[note])]
        before = same[place[note] - 1] if place[note] else None
        first, last = np.searchsorted(in_order, (starts[note] - _TOGETHER_SECONDS, starts[note] + _TOGETHER_SECONDS))
        together = [index for index in order[first:last] if index != note]
        below = np.zeros((len(_OVERTONES), 4))
        below[:, 2], below[:, 3] = _FAR, -_FAR
        for row, step in enumerate(_OVERTONES):
            other = sounding(int(midi[note]) - step, note)
            if other is not None:
                lead = starts[note] - starts[other]
                below[row] = (
                    strength[other] / strength[note], onset[other] if abs(lead) < _SOUNDS_SECONDS else 0.0,
                    min(_FAR, lead), ends[other] - ends[note],
                )
        likeliest = below[int(np.argmax(below[:, 0]))]
        above = [other for step in (12, 19, 24) if (other := sounding(int(midi[note]) + step, note)) is not None]
        rows[note] = [
            np.log(strength[note] / usual), strength[note], min(_FAR, ends[note] - starts[note]), pitch[note] / 12,
            onset[note], onset[note] - strength[note],
            *(
                (_SHORTLY, _FAR, 0.0, 0.0, 0.0) if before is None else (
                    min(_SHORTLY, starts[note] - ends[before]), min(_FAR, starts[note] - starts[before]),
                    np.log(strength[before] / strength[note]), onset[before], min(_FAR, ends[before] - starts[before]),
                )
            ),
            len(together),
            onset[together].mean() if together else usual_onset, onset[together].max() if together else 0.0,
            strength[together].mean() if together else usual,
            strength[together].max() / strength[note] if together else 0.0,
            sum(pitch[other] < pitch[note] for other in together),
            *below[:, 0], likeliest[0], (below[:, 0] > 0).sum(), *likeliest[1:],
            max((strength[other] / strength[note] for other in above), default=0.0),
        ]
    return rows


def _signs_in_the_sound(notes: Sequence[Note], activations: Mapping[str, np.ndarray], times: np.ndarray) -> np.ndarray:
    """What the model heard around each start: a dip before it, and how much else began there."""
    sound, onset = activations["note"], activations["onset"]
    everything = onset.sum(axis=1)
    rows = np.zeros((len(notes), 11))
    for row, (start, _end, midi, _strength) in zip(rows, notes):
        at, key = int(np.searchsorted(times, start)), midi - _LOWEST_MIDI

        def part(values: np.ndarray, first: int, last: int) -> np.ndarray:
            return values[max(0, at + first) : max(1, at + last)]

        before, around, after = part(sound, -10, -3)[:, key], part(sound, -5, 4)[:, key], part(sound, 2, 10)
        begins = part(onset, -8, 9)
        if len(before):
            row[0] = before.mean()
        if len(around):
            row[1] = around.min()
        if len(after):
            row[2], row[3] = after[:, key].mean(), after[:, key].max()
        if len(begins):
            row[4] = part(everything, -8, 9).max()
            row[5] = begins[:, key].max()
            row[6] = max(begins[:, max(0, key - 1)].max(), begins[:, min(onset.shape[1] - 1, key + 1)].max())
        for column, step in ((7, 12), (9, 19)):
            if key >= step and len(begins):
                row[column] = begins[:, key - step].max()
                row[column + 1] = after[:, key - step].mean() if len(after) else 0.0
    return rows


def echo_signs(
    notes: Sequence[Note], struck: Mapping[tuple[float, int], float], activations: Mapping[str, np.ndarray], times: np.ndarray
) -> np.ndarray:
    """One row of signs for every note."""
    return np.hstack([_signs_among_notes(notes, struck), _signs_in_the_sound(notes, activations, times)])


def struck_chances(
    notes: Sequence[Note],
    struck: Mapping[tuple[float, int], float],
    activations: Mapping[str, np.ndarray],
    times: np.ndarray,
    *,
    sound: str = "mix",
) -> dict[tuple[float, int], float]:
    """How likely each note is to be really struck, by its start and pitch. Empty when there is too little to compare."""
    if len(notes) < MIN_NOTES:
        return {}
    chances = probabilities(_model()[sound], echo_signs(notes, struck, activations, times))
    return {(note[0], note[2]): float(chance) for note, chance in zip(notes, chances)}


@lru_cache(maxsize=1)
def _model() -> dict[str, Trees]:
    saved = json.loads(_MODEL_PATH.read_text(encoding="utf-8"))
    if saved["version"] != STRUCK_NOTES_VERSION or saved["features"] != FEATURE_COUNT:
        raise RuntimeError("The model of struck notes does not match this version of PopEx.")
    return {sound: load_trees(saved[sound]) for sound in SOUNDS}


__all__ = ["LEAST_CHANCE", "MIN_NOTES", "SOUNDS", "STRUCK_NOTES_VERSION", "echo_signs", "struck_chances"]
