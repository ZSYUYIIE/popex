"""The beat of a recording without drums, followed on the notes that were heard in it.

A tracker listens for attacks. Where nobody drums, the loudest attacks of a recording can be the consonants of a
singer or a strummed off-beat, and the beat gets lost among them. The notes PopEx heard are cleaner: the same tracker
follows them here instead, low and long ones more than others, since those mark the beat in most music.

See docs/beat-grid.md for how often each of the two finds the beat.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from app.analysis import _TIMING_HOP, _track_beat

_SAMPLE_RATE = 22_050
_FRAMES_PER_SECOND = _SAMPLE_RATE / _TIMING_HOP
#: Fewer notes than this say too little about a beat.
MIN_NOTES = 24
_LOW_MIDI, _LOW_COUNTS = 55, 2.0
#: A note counts in full from this many seconds on; the shortest count this share.
_LONG_SECONDS, _SHORT_COUNTS = 1.0, 0.3
_ATTACK_SECONDS = 0.02
#: Beats tracked in audio come this much after the notes on them. Everything that reads beats is made for those.
_LAG_SECONDS = 0.03
_MIN_BEATS_TO_REFINE = 8

Notes = Sequence[tuple[float, float, int, float]]  # start and end in seconds, midi, confidence


def attacks(notes: Notes) -> np.ndarray:
    """How strongly notes start in each frame, in place of the attacks in the audio."""
    strength = np.zeros(int((max(note[0] for note in notes) + 1.0) * _FRAMES_PER_SECOND))
    times = np.arange(strength.size) / _FRAMES_PER_SECOND
    for start, end, midi, confidence in notes:
        near = slice(*(max(0, int((start + side * 5 * _ATTACK_SECONDS) * _FRAMES_PER_SECOND)) for side in (-1, 1)))
        weight = confidence * (_LOW_COUNTS if midi < _LOW_MIDI else 1.0)
        weight *= min(1.0, _SHORT_COUNTS + max(0.0, end - start) / _LONG_SECONDS)
        strength[near] += weight * np.exp(-0.5 * ((times[near] - start) / _ATTACK_SECONDS) ** 2)
    return np.sqrt(strength)


def beats_of_the_notes(notes: Notes, bpm: float | None = None) -> dict[str, Any] | None:
    """The timing of these notes as :mod:`app.analysis` gives it, or ``None`` when they do not say it.

    With ``bpm`` the beat is followed at about that tempo, otherwise at the one the notes suggest.
    """
    notes = [note for note in notes if note[0] >= 0]
    if len(notes) < MIN_NOTES:
        return None
    strength = attacks(notes)
    timing = _track_beat(strength, _SAMPLE_RATE, bpm=bpm)
    beats = timing["beatsSeconds"]
    if bpm is not None and len(beats) >= _MIN_BEATS_TO_REFINE:
        # A tapped tempo is a little off. The beats found with it give the real one.
        timing = _track_beat(strength, _SAMPLE_RATE, bpm=60.0 * (len(beats) - 1) / (beats[-1] - beats[0]))
    if timing["tempoBpm"] is None or len(timing["beatsSeconds"]) < 2:
        return None
    return {
        **timing,
        **{name: [seconds + _LAG_SECONDS for seconds in timing[name]] for name in ("beatsSeconds", "downbeatsSeconds")},
    }


__all__ = ["MIN_NOTES", "attacks", "beats_of_the_notes"]
