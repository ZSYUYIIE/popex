"""Where a song with drums changes its tempo, from one bar to the next or over some seconds.

A beat that is followed through such a place at one tempo goes wrong on at least one side. So the song is first compared
with itself: how long after a stroke the same is played again, in the twenty seconds before and after every moment. In a
song at one tempo that is the same on both sides. Where the tempo changes, one side is a stretched copy of the other,
and by how much says how much faster it goes. No beat has to be known for that. :class:`app.stops.Joined` then runs the
song at one tempo while its beats and bars are looked for. See docs/beat-grid.md.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

_BIN = 0.01  # seconds
_NEAR = np.exp(-0.5 * (np.arange(-6, 7) / 2.0) ** 2)  # strokes 20 ms apart still meet
_FEWEST_STROKES = 6
#: Seconds on each side that are compared, and how far the compared stretches move on each time.
_BESIDE, _STEP = 20.0, 2.0
#: After how many seconds the same may be played again, in steps of a hundredth.
_AGAIN = np.exp(np.arange(np.log(0.25), np.log(4.0), 0.01))
_MOST = 50  # hundredths by which the tempo may change, and below which it only moves
_LEAST = 4
#: How much more alike the sides must be when one is stretched, from 0 to 1. In 99 songs at one tempo it was 0.00, and
#: 0.25 or more at changes of 5% and more. A rhythm in threes over one in fours looks like a large change, so that needs more.
_LEAD, _LARGE, _LARGE_LEAD = 0.15, 25, 0.4
_OCTAVE, _NEARLY = 69, 0.7
#: The place is looked for so far around, on the strokes, with so much of the song on each side.
_REACH, _CLOSE = 5.0, 14.0
_RATIOS = np.exp(np.arange(-0.02, 0.0201, 0.0025))
_LONGEST_BAR = 8.0
MOST_CHANGES = 3
#: A tempo that changes over some seconds is written in so many steps. Shapes are tried in rounds: how long it takes, how
#: far its middle lies from the place found, and by which factor the ratio is another. In 38 songs that changed over
#: twenty seconds one of them fitted 1.10 times as well as a change at once or better, in 27 that changed at once 1.003
#: times at most.
_STEPS = 8
_SHAPES = (
    ((5.0, 10.0, 20.0, 30.0), (-6.0, -3.0, 0.0, 3.0, 6.0), (0.97, 0.985, 1.0, 1.015, 1.03)),
    ((-4.0, 0.0, 4.0), (-1.5, 0.0, 1.5), (0.993, 1.0, 1.007)),
    ((-2.0, 0.0, 2.0), (-0.7, 0.0, 0.7), (0.997, 1.0, 1.003)),
)
_SHORTEST, _FITS_BETTER, _AROUND = 3.0, 1.05, 25.0
#: Places of one change follow each other at most so closely, in seconds.
SAME_CHANGE_SECONDS = 6.0


def tempo_changes(voices: Sequence[Sequence[float]]) -> tuple[tuple[float, float], ...]:
    """When the tempo changes, and how many times as fast as at the start of the song it is from there on.

    A change that takes some seconds is given in steps.
    ``voices`` are the times at which something is played, each kind by itself.
    """
    times = [np.sort(np.asarray(voice, dtype=float)) for voice in voices if len(voice)]
    found: list[tuple[float, float]] = []
    for _number in range(MOST_CHANGES):
        known = tuple(found)
        change = _clearest_change([stretched(voice, known) for voice in times])
        if change is None:
            break
        steps = [(float(unstretched(place, known)), ratio) for place, ratio in change]
        first, last, ratio = steps[0][0], steps[-1][0], steps[-1][1]
        if any(first - _BESIDE / 2 < other < last + _BESIDE / 2 for other, _speed in found):
            break
        earlier = [item for item in found if item[0] < first]
        speed = earlier[-1][1] if earlier else 1.0
        later = [(other, following * ratio) for other, following in found if other > last]
        found = [*earlier, *((place, speed * share) for place, share in steps), *later]
    return tuple((round(place, 3), round(speed, 5)) for place, speed in found)


def stretched(seconds: float | np.ndarray, changes: Sequence[tuple[float, float]]) -> float | np.ndarray:
    """The same moments in a song that keeps the tempo of its start."""
    return _mapped(seconds, *_knots(changes))


def unstretched(seconds: float | np.ndarray, changes: Sequence[tuple[float, float]]) -> float | np.ndarray:
    """The moments of the recording for those of :func:`stretched`."""
    real, even = _knots(changes)
    return _mapped(seconds, even, real)


def _knots(changes: Sequence[tuple[float, float]]) -> tuple[np.ndarray, np.ndarray]:
    real, even, speed = [0.0], [0.0], 1.0
    for place, following in [*changes, (1e6 + (changes[-1][0] if changes else 0.0), 1.0)]:
        even.append(even[-1] + (place - real[-1]) * speed)
        real.append(place)
        speed = following
    return np.array(real), np.array(even)


def _mapped(seconds: float | np.ndarray, known: np.ndarray, wanted: np.ndarray) -> float | np.ndarray:
    return np.where(np.asarray(seconds) < 0, seconds, np.interp(seconds, known, wanted))


def _clearest_change(voices: Sequence[np.ndarray]) -> list[tuple[float, float]] | None:
    end = max((float(voice[-1]) for voice in voices), default=0.0)
    if end < 2 * _BESIDE:
        return None
    played = [_line(voice, 0.0, int(end / _BIN) + 2) for voice in voices]
    starts = np.arange(0.0, end - _BESIDE + _BIN, _STEP)
    again = [_plays_again(played, int(start / _BIN)) for start in starts]
    beside, best = round(_BESIDE / _STEP), None
    for before, after, start in zip(again, again[beside:], starts):
        if before is None or after is None:
            continue
        alike = np.array([_overlap(before, after, moved) for moved in range(-_MOST, _MOST + 1)])
        moved = int(alike.argmax())
        for other in (moved - _OCTAVE, moved + _OCTAVE):  # half or twice as fast is the same count
            if 0 <= other <= 2 * _MOST and abs(other - _MOST) < abs(moved - _MOST) and alike[other] >= _NEARLY * alike[moved]:
                moved = other
        lead = float(alike[moved] - alike[_MOST - _LEAST + 1 : _MOST + _LEAST].max())
        moved -= _MOST
        if lead >= (_LARGE_LEAD if abs(moved) > _LARGE else _LEAD) and (best is None or lead > best[0]):
            best = lead, start + _BESIDE, moved
    found = None if best is None else _closer(voices, best[1], float(np.exp(best[2] / 100)))
    return None if found is None else _in_its_shape(voices, *found)


def _in_its_shape(voices: Sequence[np.ndarray], place: float, ratio: float) -> list[tuple[float, float]]:
    """The change at once, or in steps where the song repeats itself more exactly with them."""
    around = place - _AROUND, place + _AROUND
    at_once = _repeats([(place, ratio)], voices, *around)
    best, shape = 0.0, (0.0, place, ratio)
    for lengths, aside, factors in _SHAPES:
        length, middle, share = shape
        for more in lengths:
            for moved in aside:
                for factor in factors:
                    tried = length + more, middle + moved, share * factor
                    if tried[0] >= _SHORTEST and tried[1] > tried[0] / 2:
                        fits = _repeats(_in_steps(*tried), voices, *around)
                        if fits > best:
                            best, shape = fits, tried
        if best < _FITS_BETTER * at_once:
            return [(place, ratio)]
    return _in_steps(*shape)


def _in_steps(length: float, middle: float, ratio: float) -> list[tuple[float, float]]:
    places = np.linspace(middle - length / 2, middle + length / 2, _STEPS)
    return [(float(place), float(ratio ** ((number + 1) / _STEPS))) for number, place in enumerate(places)]


def _repeats(changes: Sequence[tuple[float, float]], voices: Sequence[np.ndarray], start: float, end: float) -> float:
    """How exactly the same is played again and again between two moments, once the song is stretched."""
    start, end = (float(stretched(max(0.0, seconds), changes)) for seconds in (start, end))
    size, total = int((end - start) / _BIN), np.zeros(2 * int(_LONGEST_BAR / _BIN))
    for voice in voices:
        line = _line(stretched(voice, changes), start, size)
        if line.sum() >= _FEWEST_STROKES * _NEAR.sum():
            spectrum = np.fft.rfft(line - line.mean(), 2 * size)
            again = np.fft.irfft(spectrum * np.conj(spectrum))[: len(total)]
            total[: len(again)] += again / again[0]
    return float(np.linalg.norm(np.maximum(total[int(0.8 / _BIN) :], 0.0)))


def _line(times: np.ndarray, start: float, size: int) -> np.ndarray:
    """What is played from ``start`` on, in hundredths of a second."""
    line, at = np.zeros(size), np.round((times - start) / _BIN).astype(int)
    line[at[(at >= 0) & (at < size)]] = 1.0
    return np.convolve(line, _NEAR, "same")


def _plays_again(played: Sequence[np.ndarray], start: int) -> np.ndarray | None:
    """How often the same is played again after each of :data:`_AGAIN`, in the seconds from ``start`` on."""
    size, total = int(_BESIDE / _BIN), None
    for line in played:
        part = line[start : start + size]
        if part.sum() < _FEWEST_STROKES * _NEAR.sum():
            continue
        spectrum = np.fft.rfft(part - part.mean(), 2 * size)
        alike = np.fft.irfft(spectrum * np.conj(spectrum))[: int(_AGAIN[-1] / _BIN) + 2]
        total = alike / alike[0] if total is None else total + alike / alike[0]
    if total is None:
        return None
    found = np.interp(_AGAIN, np.arange(len(total)) * _BIN, total)
    found = found - np.convolve(found, np.ones(41) / 41, "same")
    return found / (np.linalg.norm(found) or 1.0)


def _overlap(before: np.ndarray, after: np.ndarray, moved: int) -> float:
    size = len(before)
    return float(before[max(0, moved) : size + min(0, moved)] @ after[max(0, -moved) : size + min(0, -moved)])


def _closer(voices: Sequence[np.ndarray], near: float, ratio: float) -> tuple[float, float] | None:
    """The stroke at which the change comes, and its ratio: there the groove goes on in its bars."""
    size, bar = int(_CLOSE / _BIN), int(_LONGEST_BAR / _BIN)
    strokes = np.unique(np.round(np.concatenate(voices), 2))
    strokes = strokes[(strokes > near - _REACH) & (strokes < near + _REACH)]
    strokes = strokes[np.diff(strokes, prepend=-1.0) > 0.06] if len(strokes) else strokes
    apart = np.arange(bar)
    places, later = (apart - size) % (2 * size), apart * _BIN > 0.8
    best = None
    for place in strokes:
        before = [_line(voice, place - _CLOSE, size) for voice in voices]
        pairs = [
            (voice, np.fft.rfft(line - line.mean(), 2 * size), float(np.linalg.norm(line - line.mean())))
            for voice, line in zip(voices, before) if line.sum() >= _FEWEST_STROKES * _NEAR.sum()
        ]
        if not pairs:
            continue
        again = sum(np.fft.irfft(line * np.conj(line))[:bar] / length**2 for _voice, line, length in pairs)
        again = np.maximum(again, 0.0) * later
        again /= np.linalg.norm(again) or 1.0
        for tried in ratio * _RATIOS:
            together = np.zeros(2 * size)
            for voice, line, length in pairs:
                after = _line((voice - place) * tried, 0.0, size)
                after -= after.mean()
                size_after = float(np.linalg.norm(after))
                if size_after:
                    together += np.fft.irfft(np.fft.rfft(after, 2 * size) * np.conj(line)) / (size_after * length)
            fits = float(together[places] @ again)
            if best is None or fits > best[0]:
                best = fits, float(place), float(tried)
    return None if best is None else best[1:]


__all__ = ["MOST_CHANGES", "SAME_CHANGE_SECONDS", "stretched", "tempo_changes", "unstretched"]
