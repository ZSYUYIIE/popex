"""Beats that slide to the side in the middle of a song, put back in line.

Under syncopated drums a beat tracker can leave the beat, wander for a few beats, and go on between the beats at the
right tempo. Every bar line after that is wrong. Such a slip shows by itself: the beats before it and those after it
are each as even as a click and equally fast, but the line through the ones does not meet the line through the others.

Which side lies on the beat, the beats alone cannot say. So every side is offered, with the rest of the song moved
onto it, and the music of each even stretch decides (:func:`app.groove_bars.lead_between`). See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

#: The beats a line is drawn through, and the most beats a tracker wanders for between two lines.
_SIDE, _GAP = 8, 12
#: How much more uneven the lines may be for every beat that the tracker wanders less.
_WANDERING = 0.01
#: Every beat lies this near its line, in beats, and the tempo of the two differs by no more than this share.
_EVEN, _SAME_TEMPO = 0.045, 0.02
#: A real bar with half a beat less is followed within so many beats.
_AT_ONCE = 2
#: The lines miss each other by at least this part of a beat.
_LEAST_SLIP = 0.4
#: More slips than this are a tracker that found nothing to follow, or a tempo that moves.
_MOST_SLIPS = 4


def beat_slips(beats: Sequence[float]) -> list[tuple[int, int, float]]:
    """Where the beats slide: the first beat that wanders, the first that is even again, and the slip in beats."""
    times, last = np.asarray(beats, dtype=float), len(beats) - _SIDE
    if last < _SIDE:
        return []
    places = np.arange(_SIDE) - (_SIDE - 1) / 2
    windows = np.lib.stride_tricks.sliding_window_view(times, _SIDE)
    middles, steps = windows.mean(axis=1), windows @ places / (places @ places)
    if (steps <= 0).any():
        return []
    uneven = np.abs(windows - middles[:, None] - steps[:, None] * places).max(axis=1) / steps
    found = []
    for start in range(_SIDE, last + 1):
        before = start - _SIDE
        for end in range(start, min(last, start + _GAP) + 1):
            step = (steps[before] + steps[end]) / 2
            if max(uneven[before], uneven[end]) > _EVEN or abs(steps[before] / steps[end] - 1) > _SAME_TEMPO:
                continue
            apart = (end + _SIDE / 2 - before - _SIDE / 2) / 2  # from the middle of each line to halfway between them
            missed = (middles[end] - steps[end] * apart - middles[before] - steps[before] * apart) / step
            slip = float((missed + 0.5) % 1 - 0.5)
            if abs(slip) >= _LEAST_SLIP:
                found.append((float(uneven[before] + uneven[end]) + _WANDERING * (end - start), start, end, slip))
    kept: list[tuple[int, int, float]] = []
    for _unevenness, start, end, slip in sorted(found):
        if all(end + _SIDE // 2 <= first or start >= after + _SIDE // 2 for first, after, _slip in kept):
            kept.append((start, end, slip))
    return sorted(kept)


def tracker_wandered(beats: Sequence[float]) -> bool:
    """Whether every slip took more beats than it takes to follow a bar that really is half a beat shorter or longer."""
    return all(end - start > _AT_ONCE for start, end, _slip in beat_slips(beats))


def even_stretches(beats: Sequence[float]) -> list[tuple[float, float]]:
    """From when to when the beats run evenly, before, between and after the slips."""
    slips = beat_slips(beats)
    firsts, lasts = [0, *(end for _start, end, _slip in slips)], [*(start - 1 for start, _end, _slip in slips), len(beats) - 1]
    return [(float(beats[first]), float(beats[last])) for first, last in zip(firsts, lasts)] if len(beats) else []


def beats_in_line(beats: Sequence[float]) -> list[list[float]]:
    """The beats of the whole song in line with each even stretch of it; nothing where they never slip."""
    slips = beat_slips(beats)
    if not slips or len(slips) > _MOST_SLIPS:
        return []
    times = np.asarray(beats, dtype=float)
    edges = [0, *(edge for start, end, _slip in slips for edge in (start, end)), len(times)]
    stretches = [times[first:last] for first, last in zip(edges[::2], edges[1::2])]
    steps = [float(np.median(np.diff(stretch))) for stretch in stretches]
    late = np.cumsum([0.0, *(slip for _start, _end, slip in slips)])
    lines, seen = [], []
    for own in late:
        aside = float((own + 0.25) % 1)
        if any(abs((aside - other + 0.5) % 1 - 0.5) < _LEAST_SLIP / 2 for other in seen):
            continue
        seen.append(aside)
        # No stretch moves by more than half a beat.
        moved = [stretch - ((slip - own + 0.5) % 1 - 0.5) * step for stretch, step, slip in zip(stretches, steps, late)]
        line = list(moved[0])
        for stretch, step in zip(moved[1:], steps[1:]):
            between = max(1, round((stretch[0] - line[-1]) / step))
            line += [*np.linspace(line[-1], stretch[0], between + 1)[1:-1], *stretch]
        lines.append([float(time) for time in line if time >= 0])
    return lines


def lie_apart(beats: Sequence[float], others: Sequence[float]) -> bool:
    """Whether two rows of beats over the same seconds lie more than a quarter of a beat beside each other."""
    if min(len(beats), len(others)) < 2:
        return False
    places = np.interp(beats, others, np.arange(len(others)))
    return float(np.median(np.abs(places - np.round(places)))) > 0.25


__all__ = ["beat_slips", "beats_in_line", "even_stretches", "lie_apart", "tracker_wandered"]
