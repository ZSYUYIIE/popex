"""Beats that slid onto the sixteenth beside them, and back.

Over running sixteenths a beat tracker can glide to the side for some bars and go on a sixteenth early or late at the right
tempo. A song repeats its groove, so such a stretch has the pattern of the other bars, a sixteenth to the side. The places of
all strokes and notes in the bar are compared with those of the whole song, stretch by stretch. Which side is the beat is
then said by the snare, which plays the backbeat on it.

See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

#: How many sixteenths the beat may lie beside the tracked one.
_SHIFTS = np.array([0, 1, -1])
_SLOTS = 16  # sixteenths of four beats, after which a groove repeats
#: So near a sixteenth something counts, in beats.
_NEAR = 0.09
#: The pattern is compared in stretches of so many beats. Moving to the side costs so much likelihood.
_STRETCH, _LEAVING = 8, 8.0
_ROUNDS = 6
#: The likelihood that the moves have to gain in all, and the strokes of a snare that says which side is the beat.
_LEAST_GAIN, _FEWEST_STROKES = 20.0, 16
_CLEARLY = 1.3  # so many times as many strokes as anywhere else in the beat


def beats_in_the_groove(voices: Sequence[Sequence[float]], snare: int, beats: int) -> list[float] | None:
    """The beats without slips of a sixteenth, counted in the ``beats`` tracked beats, or ``None`` where they never slip.

    ``voices`` are the places of what is played, each kind by itself, and ``snare`` is the number of the snare among them.
    """
    stretches = beats // _STRETCH
    if stretches < 4 or len(voices[snare]) < _FEWEST_STROKES:
        return None
    counts = np.array([_counted(np.asarray(voice, dtype=float), stretches) for voice in voices])  # voice, stretch, slot
    moved = np.stack([np.roll(counts, -shift, axis=2) for shift in _SHIFTS])  # shift, voice, stretch, slot
    path = np.zeros(stretches, dtype=int)
    for _round in range(_ROUNDS):
        groove = moved[path, :, np.arange(stretches)].sum(axis=0) + 0.5  # voice, slot
        likely = np.log(groove / groove.sum(axis=1, keepdims=True))
        fits = np.einsum("svtk,vk->ts", moved, likely)
        new = _likeliest(fits)
        if (new == path).all():
            break
        path = new
    shifts = _SHIFTS[path]
    if not shifts.any() or fits[np.arange(stretches), path].sum() - fits[:, 0].sum() < _LEAST_GAIN:
        return None
    on_snare = moved[path, snare, np.arange(stretches)].sum(axis=0).reshape(4, 4).sum(axis=0)  # by sixteenth of the beat
    side = int(np.argmax(on_snare))
    if side == 2 or on_snare[side] < _CLEARLY * np.delete(on_snare, side).max():
        if np.mean(shifts == 0) < 0.5:
            return None
        side = 0  # the snare does not say, and most beats are where they were tracked
    shifts = shifts + (side if side < 2 else side - 4)
    if not shifts.any() or np.abs(shifts).max() > 1:
        return None
    numbers = np.arange(beats + 1, dtype=float)
    # The tracker glides, so the beats come back gradually too.
    places = numbers + np.interp(numbers, (np.arange(stretches) + 0.5) * _STRETCH, shifts / 4)
    return [place for place in places.tolist() if 0 <= place <= beats]


def _counted(places: np.ndarray, stretches: int) -> np.ndarray:
    """How often something falls on each sixteenth of four beats, for each stretch."""
    near = places[np.abs(places * 4 - np.round(places * 4)) < 4 * _NEAR]
    counts = np.zeros((stretches, _SLOTS))
    np.add.at(counts, (np.clip(near // _STRETCH, 0, stretches - 1).astype(int), np.round(near * 4).astype(int) % _SLOTS), 1)
    return counts


def _likeliest(fits: np.ndarray) -> np.ndarray:
    total, back = fits[0] - _LEAVING * (_SHIFTS != 0) / 2, []
    for fit in fits[1:]:
        ways = total[:, None] - _LEAVING * (1 - np.eye(len(_SHIFTS)))
        back.append(np.argmax(ways, axis=0))
        total = ways.max(axis=0) + fit
    path = [int(np.argmax(total))]
    for step in reversed(back):
        path.append(int(step[path[-1]]))
    return np.array(path[::-1])


__all__ = ["beats_in_the_groove"]
