"""The beat of a song whose drums keep one steady tempo, when the beat tracker slips.

Most pop is played to a click: over a whole song the drum hits fall on the sixteenths of one tempo, and that tempo
shows to a tenth of a percent. A beat tracker knows only coarse tempos. It can lock onto one a few percent off, fall
behind, and jump a part of a beat every few bars. Every bar line, length and chord is wrong then, and following the
audio again at the right tempo slips again.

So the tracked beat is held against the drums. Only when their hits fall far better on a steady grid than on the
tracked beats, and kicks and snares lie on the beats of that grid, does it take their place. A song whose tempo
really moves fits its tracked beats better, and keeps them. See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence
import math

import numpy as np

_SIXTEENTHS = 4
#: A tempo is looked for this far around the tracked one.
_REACH = 0.07
_STEP_BPM = 0.01
_MIN_HITS, _MIN_BEATS = 40, 16
#: How sharply the hits must fall on one steady grid, from 0 to 1, and how much better than on the tracked beats.
#: In 160 test songs the grid is at most 0.16 better, but for the one whose beat slips, where it is 0.50 better.
_STEADY, _BETTER = 0.85, 0.3
#: How near a beat counts as on it, and how much of the kicks, the snares and a backbeat must be there, of 3.
_ON_THE_BEAT = 0.1
_LEAST_FIT = 2.0
_BLOCK = 256


def steady_beats(
    tracked: Sequence[float], onsets: Sequence[float], drum_hits: Sequence[tuple[float, str]]
) -> tuple[list[float], float] | None:
    """The beats that the drums keep, and their tempo; ``None`` where the ``tracked`` beats can stay.

    ``onsets`` are the times of all drum hits, and ``drum_hits`` those named ``"low"`` (kick) and ``"mid"`` (snare).
    """
    beats, hits = np.asarray(tracked, dtype=float), np.asarray(onsets, dtype=float)
    if len(beats) < _MIN_BEATS or len(hits) < _MIN_HITS or beats[-1] <= beats[0]:
        return None
    usual = 60.0 * (len(beats) - 1) / (beats[-1] - beats[0])
    tempos = np.arange(usual * (1 - _REACH), usual * (1 + _REACH), _STEP_BPM)
    sharp = np.concatenate(
        [np.abs(_turns(hits, tempos[first : first + _BLOCK, None] * _SIXTEENTHS)) for first in range(0, len(tempos), _BLOCK)]
    )
    best = int(np.argmax(sharp))
    bpm = float(tempos[best])
    inside = hits[(hits >= beats[0]) & (hits <= beats[-1])]
    if sharp[best] < _STEADY or not len(inside):
        return None
    places = np.interp(inside, beats, np.arange(len(beats)))
    if sharp[best] - abs(_turns(places, 60.0 * _SIXTEENTHS)) < _BETTER:
        return None
    # Where the sixteenths lie is known; one in four of them is the beat.
    aside = float(np.angle(_turns(hits, bpm * _SIXTEENTHS))) / (2 * math.pi) / _SIXTEENTHS
    fit, start = max((_fit(drum_hits, bpm, aside + step / _SIXTEENTHS), aside + step / _SIXTEENTHS) for step in range(_SIXTEENTHS))
    if fit < _LEAST_FIT:
        return None
    first = math.ceil(beats[0] * bpm / 60 - start - 0.5)
    last = math.floor(beats[-1] * bpm / 60 - start + 0.5)
    times = [(beat + start) * 60 / bpm for beat in range(first, last + 1)]
    return [time for time in times if time >= 0], bpm


def _turns(times: np.ndarray, bpm: np.ndarray | float) -> np.ndarray:
    """The mean place of ``times`` on a circle that turns once a beat: its length is 1 when all lie alike."""
    return np.exp(2j * math.pi * times * bpm / 60).mean(axis=-1)


def _fit(drum_hits: Sequence[tuple[float, str]], bpm: float, start: float) -> float:
    """The share of kicks on a beat, of snares on a beat, and of snares on every other one."""
    places = {voice: np.array([time * bpm / 60 - start for time, named in drum_hits if named == voice]) for voice in ("low", "mid")}

    def share(distances: np.ndarray) -> float:
        return float((np.abs(distances) < _ON_THE_BEAT).mean()) if len(distances) else 0.0

    on_a_beat = sum(share(place - np.round(place)) for place in places.values())
    return on_a_beat + max(share((places["mid"] - beat + 1) % 2 - 1) for beat in (0, 1))


__all__ = ["steady_beats"]
