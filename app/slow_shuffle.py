"""The beats of a slow shuffle, as in a slow blues, from its own backbeat.

Kick and snare take turns on the beat, the bass plays every beat, and the hi-hat swings: long and short strokes, the short one
two thirds into the beat. At 60 that is so slow that trackers follow twice the speed, three beats for every two, or wander in
between. The snares alone say the beat then: they are two beats apart. The rest has to agree with them.

See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

_SLOWEST_BPM, _FASTEST_BPM = 45.0, 85.0
_FEWEST_SNARES = 8
#: So far from its place a snare may be, in pairs of beats, and how many pairs in a row may lack one.
_NEAR_PAIR, _LONGEST_GAP = 0.06, 4
#: The share of pairs of beats with a snare, and of snares that belong to them. The others are ghost strokes or misheard.
_REGULAR, _BACKBEAT = 0.85, 0.5
#: So near its place a stroke counts, in beats, and a bass note.
_NEAR, _NEAR_BASS = 0.1, 0.2
#: The share of beats between two snares with a kick, and of the even and of the odd beats with a bass note.
_KICKS, _WALKING = 0.7, 0.55
#: The short stroke of a slow shuffle is two thirds into the beat or a little later.
_SHORT_FROM, _SHORT_TO = 0.58, 0.84
#: The share of short strokes, and of those that a shuffle explains.
_SHORT, _EXPLAINED = 0.1, 0.85
#: Where no hi-hat is heard, next to nothing is beside the beat.
_BARE = 0.95


def slow_shuffle_beats(
    strokes: Sequence[float], snares: Sequence[float], kicks: Sequence[float], bass: Sequence[float], end: float
) -> tuple[tuple[float, ...], bool] | None:
    """The beats in seconds up to ``end`` and whether short strokes are heard, if all these make a slow shuffle; else ``None``."""
    found = _backbeat(np.unique(np.asarray(snares, dtype=float)))
    if found is None:
        return None
    backbeat, pair = found
    pairs = np.round(np.diff(backbeat) / pair)
    numbers = np.concatenate([[0.0], np.cumsum(2 * pairs)])
    before, after = int(backbeat[0] // (pair / 2)), max(0, int((end - backbeat[-1]) // (pair / 2)))
    places = np.arange(-before, numbers[-1] + after + 1)
    beats = np.interp(places, numbers, backbeat)
    beats = np.where(places < 0, backbeat[0] + places * pair / 2, np.where(places > numbers[-1], backbeat[-1] + (places - numbers[-1]) * pair / 2, beats))

    def counted(times: Sequence[float]) -> np.ndarray:
        at = np.asarray(times, dtype=float)
        return np.interp(at[(at >= beats[0]) & (at <= beats[-1])], beats, places)

    hits, low, kicked = counted(strokes), counted(bass), counted(kicks)
    between = np.arange(1, numbers[-1], 2)
    if not len(hits) or not len(low) or not len(kicked) or np.mean(np.abs(between[:, None] - kicked).min(axis=1) < _NEAR) < _KICKS:
        return None
    beat, short = float(np.mean(np.abs(hits - np.round(hits)) < _NEAR)), float(np.mean((hits % 1 > _SHORT_FROM) & (hits % 1 < _SHORT_TO)))
    if beat + short < _EXPLAINED or short < _SHORT and beat < _BARE:
        return None
    held = np.abs(places[:, None] - low).min(axis=1) < _NEAR_BASS
    return (tuple(beats.tolist()), short >= _SHORT) if min(held[::2].mean(), held[1::2].mean()) >= _WALKING else None


def _backbeat(snares: np.ndarray) -> tuple[np.ndarray, float] | None:
    """The longest row of ``snares`` that are evenly apart, and how far; ``None`` if it is no backbeat of a slow song."""
    if len(snares) < _FEWEST_SNARES:
        return None
    apart = snares[None, :] - snares[:, None]
    slow = np.sort(apart[(apart >= 120.0 / _FASTEST_BPM) & (apart <= 120.0 / _SLOWEST_BPM)])
    if not len(slow):
        return None
    alike = np.searchsorted(slow, slow * (1 + _NEAR_PAIR)) - np.searchsorted(slow, slow * (1 - _NEAR_PAIR))
    pair = float(np.median(slow[np.abs(slow / slow[int(np.argmax(alike))] - 1) <= _NEAR_PAIR]))
    length, before = np.ones(len(snares), dtype=int), np.full(len(snares), -1)
    for index in range(1, len(snares)):
        pairs = apart[:index, index] / pair
        whole = np.round(pairs)
        fits = np.flatnonzero((whole >= 1) & (whole <= _LONGEST_GAP) & (np.abs(pairs - whole) <= _NEAR_PAIR * whole))
        if len(fits):
            before[index] = fits[int(np.argmax(length[fits]))]
            length[index] = length[before[index]] + 1
    row = [int(np.argmax(length))]
    while before[row[-1]] >= 0:
        row.append(int(before[row[-1]]))
    chosen = snares[row[::-1]]
    regular = len(chosen) >= _REGULAR * ((chosen[-1] - chosen[0]) / pair + 1)
    return (chosen, pair) if regular and len(chosen) >= max(_FEWEST_SNARES, _BACKBEAT * len(snares)) else None


__all__ = ["slow_shuffle_beats"]
