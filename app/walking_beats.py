"""The beats of jazz without a drummer, told by its walking bass.

A tracker needs strokes that come again and again. Where only a piano, a guitar or a voice plays over a walking bass, it often
counts half or three fifths of the beats. But the bass plays one note on each of them. So a line is led along the bass notes, and
it is the beat when the other instruments swing over it: what they play between the beats comes about two thirds into them,
and next to nothing one third into them or halfway. See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

_FEWEST_NOTES, _FEWEST_STEADY = 32, 4
_SLOWEST_BPM, _FASTEST_BPM = 90.0, 250.0
#: Bass notes closer than this are one, and so near the usual step, in steps, two are one beat apart.
_TOGETHER_SECONDS, _STEADY = 0.1, 0.12
#: A bass note so near the expected beat is on it. The beat moves halfway to it, and the step a little.
_CAUGHT, _TO_THE_NOTE, _TO_THE_STEP = 0.2, 0.5, 0.1
_ON, _LEAST_ON, _LEAST_HELD, _LEAST_MOVING = 0.15, 0.7, 0.6, 0.82
#: Parts of a beat, and how much of what the others play may or must be there.
_FIRST_THIRD, _HALF, _SHORT = (0.25, 0.42), (0.42, 0.56), (0.56, 0.78)
_MOST_FIRST_THIRD, _MOST_HALF, _LEAST_SHORT, _LEAST_SWUNG = 0.06, 0.1, 0.1, 0.75


def beats_of_a_walk(bass: Sequence[tuple[float, int]], others: Sequence[float]) -> list[float] | None:
    """The beats in seconds that the bass walks on, or ``None`` where it does not walk or the ``others`` do not swing over it.

    ``bass`` has the start and the MIDI note of every bass note, ``others`` the starts of all other notes.
    """
    if len(bass) < _FEWEST_NOTES or not len(others):
        return None
    line = sorted(bass)
    notes = [line[0]]
    for note in line[1:]:
        if note[0] - notes[-1][0] > _TOGETHER_SECONDS:
            notes.append(note)
    starts, played = np.array([start for start, _midi in notes]), np.asarray(others, dtype=float)
    gaps = np.diff(starts)
    if len(starts) < _FEWEST_NOTES or not 60 / _FASTEST_BPM <= (step := float(np.median(gaps))) <= 60 / _SLOWEST_BPM:
        return None
    if np.mean([one[1] != other[1] for one, other in zip(notes, notes[1:])]) < _LEAST_MOVING:
        return None
    first, count = _longest(np.abs(gaps / step - 1) < _STEADY)
    if count < _FEWEST_STEADY:
        return None
    step = float(np.mean(gaps[first : first + count]))
    begin, end = min(starts[0], played.min()), max(starts[-1], played.max())
    before = _led(starts, starts[first], step, begin - _CAUGHT * step, -1)
    beats = np.array([*before[::-1], starts[first], *_led(starts, starts[first], step, end + step / 2, 1)])
    places = np.interp(starts, beats, np.arange(len(beats)))
    on = np.mean(np.abs(places - np.round(places)) < _ON)
    held = np.mean(np.abs(places[:, None] - np.arange(len(beats))).min(axis=0) < _CAUGHT)
    if on < _LEAST_ON or held < _LEAST_HELD or not _swung(np.interp(played, beats, np.arange(len(beats))) % 1):
        return None
    return [float(beat) for beat in beats if beat >= 0]


def _longest(steady: np.ndarray) -> tuple[int, int]:
    """Where the longest row of even steps begins, and how many there are."""
    best, count = (0, 0), 0
    for index, even in enumerate(steady):
        count = count + 1 if even else 0
        if count > best[1]:
            best = index - count + 1, count
    return best


def _led(starts: np.ndarray, at: float, step: float, until: float, way: int) -> list[float]:
    """The beats from ``at`` on, forwards or backwards, each drawn to the bass note beside it."""
    beats = []
    while (until - at - way * step) * way > 0:
        at += way * step
        aside = float(starts[np.argmin(np.abs(starts - at))]) - at
        if abs(aside) < _CAUGHT * step:
            at, step = at + _TO_THE_NOTE * aside, step + way * _TO_THE_STEP * aside
        beats.append(at)
    return beats


def _swung(parts: np.ndarray) -> bool:
    share = lambda span: float(np.mean((parts >= span[0]) & (parts < span[1])))  # noqa: E731
    short, on = share(_SHORT), float(np.mean((parts < 0.1) | (parts >= 0.9)))
    return share(_FIRST_THIRD) <= _MOST_FIRST_THIRD and share(_HALF) <= _MOST_HALF and short >= _LEAST_SHORT and short + on >= _LEAST_SWUNG


__all__ = ["beats_of_a_walk"]
