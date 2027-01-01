"""The beats of swing, where a tracker counts half or two thirds of them, three for every four, or the short strokes between.

A ride cymbal swings: long and short strokes in turn, the short one two thirds into the beat, and nothing one third into
it. A bass walks along on every beat. Trackers that know pop lose themselves in that. Whatever they follow is related to
the played beat by thirds, so a few ways to count are compared, and the one under which the cymbal swings and the bass
walks is the beat. Straight music swings under none of them, and a song with full triplets plays the first third too. In a
ballad the bass plays every other beat.

See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

#: Played beats for one tracked beat. In 3/4 a tracker likes to count two beats to the bar.
_WAYS = (1.0, 2.0, 4 / 3, 3 / 2)
_FASTEST_BPM = 240.0
#: A ballad swings too. Its bass plays every other beat, and a tracker that knows pop counts the thirds of its beats, or
#: three for every two. Only the strokes can say so then, and have to say it more clearly than where a bass walks.
_BALLAD_WAYS, _SLOWEST_BALLAD_BPM, _FASTEST_BALLAD_BPM = (1.0, 2 / 3, 1 / 3), 45.0, 80.0
_BALLAD_STRAY, _BALLAD_EXPLAINED, _BALLAD_BASS = 0.04, 0.9, 0.6
#: So near its place a stroke counts, in beats, and a bass note.
_NEAR, _NEAR_BASS = 0.08, 0.2
#: The share of strokes two thirds into the beat and one third into it, and of beats with a bass note.
_SHORT, _STRAY, _WALKING = 0.10, 0.10, 0.40
#: The share of strokes that swing explains: those on the beat and the short ones.
_EXPLAINED = 0.75
#: A busy drummer adds strokes that swing does not explain. Where the first third stays empty and the bass plays most of the even
#: and of the odd beats, fewer explained ones do. And where nearly all of them are, the bass may leave out more of every other beat.
_CLEAR_STRAY, _BUSY_EXPLAINED, _BUSY_WALKING = 0.04, 0.65, 0.55
_SURE_EXPLAINED, _SURE_WALKING = 0.9, 0.2
#: The place of the beat is judged in stretches of so many beats, and leaving it costs so many strokes.
_STRETCH, _LEAVING = 16, 6.0
_FEWEST_STROKES, _FEWEST_BEATS = 40, 32


@dataclass(frozen=True)
class SwungBeats:
    """Played beats, counted in tracked beats, and how many there are for each tracked one."""

    places: tuple[float, ...]
    for_each: float
    moved: bool


def swung_beats(strokes: Sequence[float], bass: Sequence[float], beats: int, bpm: float) -> SwungBeats | None:
    """The beats under which the cymbal swings and the bass walks, or plays every other beat of a ballad; else ``None``.

    ``strokes`` are all drum hits and ``bass`` the starts of bass notes, both counted in the ``beats`` tracked beats.
    """
    hits, low = np.asarray(strokes, dtype=float), np.asarray(bass, dtype=float)
    if len(hits) < _FEWEST_STROKES:
        return None
    best = None
    ways = [(ratio, False) for ratio in _WAYS if ratio * bpm <= _FASTEST_BPM]
    ways += [(ratio, True) for ratio in _BALLAD_WAYS if _SLOWEST_BALLAD_BPM <= ratio * bpm <= _FASTEST_BALLAD_BPM]
    for ratio, ballad in ways:
        if beats * ratio < _FEWEST_BEATS or ballad and best is not None:
            continue
        # Strokes on the beat and two thirds into it share one place on thirds, which the tracked beats may miss a little.
        late = float(np.angle(np.mean(np.exp(2j * np.pi * 3 * hits * ratio)))) / (2 * np.pi * 3)
        of_hits, of_low = hits * ratio - late, low * ratio - late
        places, moved = _beats_of(of_hits, of_low, int(beats * ratio))
        explained = _explained(of_hits, of_low, places, ballad)
        if explained is not None and (best is None or explained > best[0]):
            best = explained, SwungBeats(tuple(at for at in ((places + late) / ratio).tolist() if 0 <= at <= beats), ratio, moved)
    return best[1] if best is not None else None


def _beats_of(hits: np.ndarray, low: np.ndarray, beats: int) -> tuple[np.ndarray, bool]:
    """The likeliest beats, each of them on a count or a third before or after it, and whether any is off its count."""
    stretches = max(1, beats // _STRETCH)
    of_hits, of_low = np.clip(hits // _STRETCH, 0, stretches - 1), np.clip(low // _STRETCH, 0, stretches - 1)
    thirds = np.arange(3) / 3
    fits = np.array([
        [
            np.sum(_off(hits[of_hits == stretch] - third) < _NEAR) + np.sum(_off(hits[of_hits == stretch] - third - 2 / 3) < _NEAR)
            + np.sum(_off(low[of_low == stretch] - third) < _NEAR_BASS / 2)
            for third in thirds
        ]
        for stretch in range(stretches)
    ], dtype=float)
    total, back = fits[0], []
    for fit in fits[1:]:
        ways = total[:, None] - _LEAVING * (1 - np.eye(3))
        back.append(np.argmax(ways, axis=0))
        total = ways.max(axis=0) + fit
    path = [int(np.argmax(total))]
    for step in reversed(back):
        path.append(int(step[path[-1]]))
    path.reverse()
    shifts = [(path[0] + 1) % 3 - 1]
    for third in path[1:]:
        shifts.append(shifts[-1] + (third - shifts[-1] + 1) % 3 - 1)
    middles = (np.arange(stretches) + 0.5) * _STRETCH
    numbers = np.arange(-1, beats + 2, dtype=float)
    # Between two stretches the beat slides over a few beats, so none is much longer than the others.
    knots = [(at + side * 2, shift) for at, pair in zip(middles[:-1] + _STRETCH / 2, zip(shifts, shifts[1:])) for side, shift in zip((-1, 1), pair)]
    moves = np.interp(numbers, *zip(*knots)) if knots else np.full(len(numbers), float(shifts[0]))
    places = numbers + moves / 3
    return places[(places >= 0) & (places <= beats)], any(shifts)


def _explained(hits: np.ndarray, low: np.ndarray, places: np.ndarray, ballad: bool) -> float | None:
    """The share of strokes that swing explains, when the cymbal swings under these beats and the bass fits it."""
    counted = np.interp(hits[(hits >= places[0]) & (hits <= places[-1])], places, np.arange(len(places)))
    if not len(counted):
        return None
    beat, stray, straight, short = (float(np.mean(_off(counted - place) < _NEAR)) for place in (0.0, 1 / 3, 1 / 2, 2 / 3))
    if short < _SHORT or stray > _STRAY or straight > _STRAY or beat + short < _BUSY_EXPLAINED:
        return None
    held = np.array([np.any(np.abs(low - place) < _NEAR_BASS) for place in places])
    if ballad:
        clear = stray <= _BALLAD_STRAY and straight <= _BALLAD_STRAY and beat + short >= _BALLAD_EXPLAINED
        return beat + short if clear and max(held[::2].mean(), held[1::2].mean()) >= _BALLAD_BASS else None
    # On even and on odd beats, since a bass that leaves out every other beat does not walk.
    fewer, clear = min(held[::2].mean(), held[1::2].mean()), stray <= _CLEAR_STRAY
    if beat + short < _EXPLAINED:
        return beat + short if clear and fewer >= _BUSY_WALKING else None
    sure = clear and straight <= _CLEAR_STRAY and beat + short >= _SURE_EXPLAINED
    return beat + short if held.mean() >= _WALKING and fewer >= (_SURE_WALKING if sure else _WALKING / 1.5) else None


def _off(places: np.ndarray) -> np.ndarray:
    return np.abs((places + 0.5) % 1 - 0.5)


__all__ = ["SwungBeats", "swung_beats"]
