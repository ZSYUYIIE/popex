"""Which of the seven notes of a key signature is home.

A key signature says which notes a song uses, not where it rests: no sharps or
flats is C major, A minor, or now and then G Mixolydian or D Dorian. Time alone
misleads, because many songs stay on the dominant for long. A listener goes by the
chords: what the song opens and closes with, where the dominant resolves, and
which note the melody rests on. The weights below say how much each sign counts.
They were fitted by ``scripts/fit_home_note.py`` on the published chords, keys and
melodies of 781 songs of POP909 (MIT); see docs/engraving.md.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from statistics import median
from typing import Any

import numpy as np

#: Semitones from the signature's major tonic to its seven notes, and the mode that rests there.
DEGREES = (0, 2, 4, 5, 7, 9, 11)
MODES = ("ionian", "dorian", "phrygian", "lydian", "mixolydian", "aeolian", "locrian")
_MINOR_DEGREES = frozenset({1, 2, 5, 6})
Chord = tuple[float, int, bool]  # length in beats, root above the major tonic, minor or diminished
Tone = tuple[float, float, int]  # start and length in beats, note above the major tonic

# Time on the home chord, on its dominant, on its major dominant in minor, on its subdominant;
# the last and the first chord; dominants that go home; long melody notes on it; the last one.
WEIGHTS = np.array([6.27, 3.25, 7.72, 3.56, 0.51, 1.03, 1.11, 3.44, 0.60])
# The published keys are major or minor only. The other modes are rare, so they need clear signs.
BIAS = np.array([0.0, -3.0, -4.0, -4.0, -3.0, 0.54, -99.0])
# G F C G is the usual way to rest on G with the notes of C major, and Dm G the usual way to
# rest on D. Their mark is that they open at home and that G never leads to C. Such a song
# needs no clearer signs than one in major or minor.
_OPENS_AT_HOME, _GOES_HOME = 5, 6
_DORIAN, _MIXOLYDIAN = 1, 4
WITHOUT_CADENCE = 0.0
# A home whose chord takes less than this share of the time is unlikely, however well the
# rest fits. The fitted songs all play their home chord, so this is a rule and no weight.
_HARDLY_PLAYED, _WITHOUT_ITS_CHORD = 0.02, -3.0
_LONG_NOTE = 1.5  # times the usual melody note
MIN_CHORDS = 4
_MELODY_LINES = ("vocals", "mix_melody", "full_mix")
_CHORD = re.compile(r"([A-G])([#b]?)([^/]*)")
_LETTERS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def home_signs(chords: Sequence[Chord], melody: Sequence[Tone]) -> np.ndarray:
    """One row of signs for each of the seven notes of the signature."""
    total = sum(length for length, _root, _minor in chords) or 1.0
    moves = [(first, second) for first, second in zip(chords, chords[1:]) if first[1] != second[1]]
    usual = median(length for _start, length, _note in melody) if melody else 0.0
    long_notes = [tone for tone in melody if tone[1] >= _LONG_NOTE * usual]
    long_total = sum(length for _start, length, _note in long_notes) or 1.0

    def share(root: int, minor: bool | None = None) -> float:
        root %= 12
        return sum(length for length, at, kind in chords if at == root and minor in (None, kind)) / total

    rows = []
    for degree, home in enumerate(DEGREES):
        small, fifth = degree in _MINOR_DEGREES, (home + 7) % 12
        rows.append([
            share(home, small),
            share(fifth),
            share(fifth, False) if small else 0.0,
            share(home + 5),
            float(bool(chords) and chords[-1][1] == home),
            float(bool(chords) and chords[0][1] == home),
            sum(first[1] == fifth and second[1] == home for first, second in moves) / max(1, len(moves)),
            sum(length for _start, length, note in long_notes if note == home) / long_total,
            float(bool(melody) and melody[-1][2] == home),
        ])
    return np.array(rows)


def home_chances(measures: Sequence[Mapping[str, Any]], major_tonic: int) -> list[float] | None:
    """How likely each of the seven notes is home, or ``None`` with too few chords to tell.

    ``measures`` are the score's bars with their ``harmony``; ``major_tonic`` is
    the pitch class of the signature's major key.
    """
    chords: list[Chord] = []
    for measure in measures:
        for entry in measure.get("harmony") or ():
            if not isinstance(entry, Mapping) or entry.get("unresolved") or not isinstance(entry.get("symbol"), str):
                continue
            match = _CHORD.match(entry["symbol"].strip())
            try:
                start, end = float(entry["startBeat"]), float(entry["endBeat"])
            except (KeyError, TypeError, ValueError):
                continue
            if match is None or end <= start:
                continue
            root = (_LETTERS[match[1]] + {"#": 1, "b": -1, "": 0}[match[2]] - major_tonic) % 12
            small = match[3].startswith(("dim", "o", "-")) or (match[3].startswith("m") and not match[3].startswith("maj"))
            if chords and chords[-1][1:] == (root, small):
                chords[-1] = (chords[-1][0] + end - start, root, small)
            else:
                chords.append((end - start, root, small))
    if len(chords) < MIN_CHORDS:
        return None
    lines = {note.get("sourceKind") for measure in measures for note in measure["notes"]}
    line = next((kind for kind in _MELODY_LINES if kind in lines), None)
    melody = sorted(
        (float(note["quantizedBeat"]), float(note["quantizedDurationBeats"]), (note["midiNote"] - major_tonic) % 12)
        for measure in measures for note in measure["notes"] if line is not None and note.get("sourceKind") == line
    )
    signs = home_signs(chords, melody)
    bias = BIAS.copy()
    if signs[0, _GOES_HOME] == 0.0:
        for degree in (_DORIAN, _MIXOLYDIAN):
            if signs[degree, _OPENS_AT_HOME]:
                bias[degree] = WITHOUT_CADENCE
    scores = signs @ WEIGHTS + bias + np.where(signs[:, 0] < _HARDLY_PLAYED, _WITHOUT_ITS_CHORD, 0.0)
    chances = np.exp(scores - scores.max())
    return [float(value) if math.isfinite(value) else 0.0 for value in chances / chances.sum()]


__all__ = ["BIAS", "DEGREES", "MIN_CHORDS", "MODES", "WEIGHTS", "home_chances", "home_signs"]
