"""Bars of five and seven beats in songs with drums.

Where kicks and snares gather on one beat of three or four, :func:`app.beat_grid.infer_meter` hears it. In 5/4 and 7/4
they gather nowhere in those counts. But a band plays much the same in every bar, so the song is laid over itself a few
beats later: what is played then falls together best after one whole bar, and after two. Five or seven beats are taken
only where they win clearly. A slow song whose eighths were followed as beats falls together after ten or fourteen.
See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import NamedTuple

import numpy as np

ODD_METRES = (5, 7)
#: Followed this fast, beats can be the eighths of a slow song.
_SLOWEST_EIGHTHS_BPM = 96.0
_SLOTS = 4  # sixteenths of a beat
_FEWEST_BARS = 6
_FEWEST_STROKES = 8  # of a voice that has a say
#: How alike one bar and two bars later the song must be at least, and how much more than at any other count, from -1 to 1.
_ALIKE, _LEAD = 0.1, 0.05
#: Half or a quarter of the bar is the real bar when the song is as alike after it, but for this share. In bars of seven quarters
#: the halves do not even share their hi-hats.
_ALIKE_IN_PARTS, _ALIKE_LIKE_WHOLE = 0.2, 0.6


class OddMetre(NamedTuple):
    """Five or seven beats per bar, how clearly they win, and how many of the followed beats one beat takes."""

    beats_per_bar: int
    confidence: float
    followed_per_beat: int


def odd_metre(
    beats: Sequence[float] | None,
    voices: Sequence[Sequence[float]],
    notes: Sequence[tuple[float, float, int, float]],
    *,
    pulses_are_beats: bool = False,
) -> OddMetre | None:
    """Five or seven beats per bar where the song clearly repeats so, or ``None``.

    ``voices`` are the times at which kick, snare, other drums and bass are played, each by itself, and ``notes`` all
    pitched notes, as in ``(start, end, midi, weight)``. ``pulses_are_beats`` says that the beats are known to be
    quarters.
    """
    times = np.asarray(beats if beats is not None else (), dtype=float)
    if len(times) < _FEWEST_BARS * max(ODD_METRES) or np.any(np.diff(times) <= 0):
        return None
    played = strokes_by_beat(times, voices, notes)
    if not played:
        return None
    found = _clearest(played, ODD_METRES, (3, 4))
    if found is not None:
        return OddMetre(*found, 1)
    if pulses_are_beats or 60.0 / float(np.median(np.diff(times))) < _SLOWEST_EIGHTHS_BPM:
        return None
    found = _clearest(played, tuple(2 * metre for metre in ODD_METRES), (3, 4, 5, 6, 7, 8, 12, 16))
    return None if found is None else OddMetre(found[0] // 2, found[1], 2)


def bars_in_one(
    beats: Sequence[float], beats_per_bar: int, voices: Sequence[Sequence[float]], notes: Sequence[tuple[float, float, int, float]]
) -> int:
    """How many real bars a bar of five or seven of these beats holds: one, or two or four of 5/8 or 7/8."""
    sixteenths = np.interp(np.arange(0, len(beats) - 1 + 1e-9, 1 / _SLOTS), np.arange(len(beats)), np.asarray(beats, dtype=float))
    played = strokes_by_beat(sixteenths, voices, notes)
    whole = _likeness(played, beats_per_bar * _SLOTS) if played else 0.0
    return next(
        (parts for parts in (4, 2) if played and _likeness(played, beats_per_bar * _SLOTS // parts) >= max(_ALIKE_IN_PARTS, _ALIKE_LIKE_WHOLE * whole)), 1
    )


def bars_around(
    start: int, count: int, *, first: float, end: int, others: Sequence[tuple[float, int]] = ()
) -> list[tuple[int, int]]:
    """Bars of ``count`` eighths on both sides of ``start``, as ``(first eighth, eighths)``.

    They reach from the one that is not over at ``first`` to the last that starts before ``end``. Each of the ``others``
    stands where a bar starts nearest to it, with a number of eighths of its own, and moves the bars beyond it.
    """
    left = list(others)

    def length(place: int, edge: Callable[[tuple[float, int]], float]) -> int:
        near = min(left, key=lambda other: abs(edge(other) - place), default=None)
        if near is None or abs(edge(near) - place) >= count / 2:
            return count
        left.remove(near)
        return near[1]

    bars, place = [], start
    while place < end:
        bars.append((place, length(place, lambda other: other[0])))
        place += bars[-1][1]
    place = start
    while place > first and place >= 0:
        eighths = length(place, lambda other: other[0] + other[1])
        place -= eighths
        bars.insert(0, (place, eighths))
    return [(place, eighths) for place, eighths in bars if place + eighths > first]


def _clearest(played: Sequence[np.ndarray], counts: Sequence[int], rivals: Sequence[int]) -> tuple[int, float] | None:
    """The one of ``counts`` after which the song repeats more clearly than after any other, and its lead."""
    alike = {count: (_likeness(played, count), _likeness(played, 2 * count)) for count in (*rivals, *counts)}
    ranked = sorted(alike, key=lambda count: -sum(alike[count]))
    best = ranked[0]
    lead = (sum(alike[best]) - sum(alike[ranked[1]])) / 2
    if best not in counts or min(alike[best]) < _ALIKE or lead < _LEAD:
        return None
    return best, round(min(1.0, lead), 3)


def strokes_by_beat(
    beats: Sequence[float], voices: Sequence[Sequence[float]], notes: Sequence[tuple[float, float, int, float]]
) -> list[np.ndarray]:
    """For every voice with a say, in which sixteenths of each beat it is played more than on average.

    The notes are one voice, in which the names of the notes are kept apart.
    """
    times = np.asarray(beats, dtype=float)
    played = [_by_beat(times, voice, np.zeros(len(voice), dtype=int), 1) for voice in voices]
    played.append(_by_beat(times, [note[0] for note in notes], np.array([note[2] % 12 for note in notes], dtype=int), 12))
    return [voice - voice.mean(axis=0) for voice in played if voice.sum() >= _FEWEST_STROKES]


def _by_beat(times: np.ndarray, starts: Sequence[float], rows: np.ndarray, count: int) -> np.ndarray:
    """For every beat, in which of its sixteenths something starts, by row."""
    found = np.zeros((count, len(times) * _SLOTS + 1))
    places = np.interp(np.asarray(starts, dtype=float), times, np.arange(len(times)), left=-1, right=-1)
    inside = places >= 0
    found[rows[inside], np.round(places[inside] * _SLOTS).astype(int)] = 1.0
    return found[:, :-1].reshape(count, len(times), _SLOTS).transpose(1, 0, 2).reshape(len(times), -1)


def _likeness(played: Sequence[np.ndarray], later: int) -> float:
    """How alike the song is to itself so many beats later, on average over its voices."""
    found = []
    for voice in played:
        first, second = voice[:-later], voice[later:]
        size = float(np.sqrt((first**2).sum() * (second**2).sum()))
        found.append(float((first * second).sum()) / size if size else 0.0)
    return float(np.mean(found))


__all__ = ["ODD_METRES", "OddMetre", "bars_in_one", "odd_metre", "strokes_by_beat"]
