"""Beats a musician tapped along with the recording, placed on the notes they were meant for.

Where a player stretches time freely, a beat tracker follows the wrong pulse or
loses it. A musician does not: they tap every beat, starting on beat 1 of a bar,
and the bars follow the taps. A hand is some 20 to 50 ms late and uneven, so and
wireless headphones add more, so the whole is moved back first and then each tap
goes to the attack it was meant for. Every tap counts as one beat, however long
the player waited on a note; only where nobody tapped for longer than a held
note lasts are the beats in between filled in, and where a single tap or two are missing while the music goes on evenly.
"""

from __future__ import annotations

from collections.abc import Sequence
from bisect import bisect_left
import math
import statistics

import numpy as np

_NEAR_SECONDS = 0.12
_TOGETHER_SECONDS = 0.02
_LIKELY_SECONDS = 0.07
_SAME_ATTACK_SECONDS = 0.03
#: Two taps this near each other, against the taps around them, were one.
_DOUBLE_SHARE = 0.3
_AROUND = 4
#: More beats than this without a tap were not a held note: the musician stopped tapping.
_LONGEST_HELD = 4.5
#: Around a tap that was left out the others are this even, and something is struck this near to its place.
_EVEN_SHARE, _GOES_ON_SECONDS = 0.2, 0.05
#: How late the taps may be on the whole, and how late they usually are.
_LATENESSES = np.arange(-0.06, 0.3001, 0.01)
_USUAL_LATENESS, _LATENESS_SPREAD, _LATENESS_SPREAD_ALONE = 0.03, 0.25, 0.15
#: The first beats of the bars say more about it than the others. They are four taps apart, unless another number fits this
#: much better.
_BARS_COUNT, _BARS_OF, _NOT_IN_FOUR, _CLEAR_BARS = 1.5, (3, 5, 7), 1.2, 1.2

#: How many eighths a tap can stand for in a part in 7/8 or 5/8, what it costs to tap past the first beat of a bar,
#: and how many of the taps beside the part tell how long a quarter is.
_TAPPED_EIGHTHS, _BAR_NOT_TAPPED, _TAPS_BESIDE = (1, 2, 3, 4), 0.1, 16
#: Two gaps in a row this far apart are uneven, unless nearly all of them then stand for the same length.
_UNEVEN, _MOSTLY_EVEN = 1.25, 0.9
#: Taps this near each other, in seconds, can only be eighths.
_ONLY_EIGHTHS = 0.2
#: How fast the eighth follows the taps, how many taps tell how long it is, and how far off they may be on average.
_FOLLOW, _TAPS_TO_JUDGE, _DOUBTFUL_TAP = 0.1, 64, 0.018


def without_double_taps(taps: Sequence[float]) -> list[float]:
    """The taps without those that bounced."""
    kept = [float(taps[0])]
    for index in range(1, len(taps)):
        near = taps[max(0, index - _AROUND) : index + _AROUND + 1]
        usual = statistics.median(b - a for a, b in zip(near, near[1:]))
        if taps[index] - kept[-1] >= _DOUBLE_SHARE * usual:
            kept.append(float(taps[index]))
    return kept


def place_taps(taps: Sequence[float], attacks: Sequence[tuple[float, float]], *, whole_bars: bool = True) -> list[float]:
    """Move each tap to the attack it was meant for. ``attacks`` are ``(seconds, strength)``.

    The likeliest attack is near the tap and struck by many or strong notes at
    once. How late the taps are on the whole is found first and allowed for, without ``whole_bars`` not by the first taps of
    the bars, because their bars end between two taps.
    """
    beats = _with_untapped(with_missed_taps(without_double_taps(taps), attacks)[0])
    if not attacks:
        return beats
    times, strengths = (np.array(column, dtype=float) for column in zip(*sorted(attacks)))
    late = _lateness(np.array(beats), times, strengths, whole_bars)
    placed = _nearest_attacks([tap - late for tap in beats], times, strengths)
    late += statistics.median(tap - late - place for tap, place in zip(beats, placed))
    placed = _nearest_attacks([tap - late for tap in beats], times, strengths)
    # Two taps never share an attack, and none passes another.
    for index in range(1, len(placed)):
        if placed[index] - placed[index - 1] < _DOUBLE_SHARE * (beats[index] - beats[index - 1]):
            placed[index] = max(beats[index] - late, placed[index - 1] + 0.5 * (beats[index] - beats[index - 1]))
    return [max(0.0, round(value, 4)) for value in placed]


def with_missed_taps(taps: Sequence[float], attacks: Sequence[tuple[float, float]]) -> tuple[list[float], list[float]]:
    """The taps with those that a hand left out while the music went on, and the left out ones alone.

    One or two beats are missing where the tempo is steady on both sides, the gap is as long as two or three of its beats
    and something is struck on each beat inside. A player who waits on a note leaves it empty, and that is one beat.
    """
    filled, missed, starts = [float(taps[0])], [], sorted(start for start, _strength in attacks)
    steps = [b - a for a, b in zip(taps, taps[1:])]
    for index, gap in enumerate(steps):
        near = [*steps[max(0, index - _AROUND) : index], *steps[index + 1 : index + 1 + _AROUND]]
        usual = statistics.median(near) if len(near) >= _AROUND else 0.0
        count = round(gap / usual) if usual else 1
        even = [step for step in near if abs(step / usual - 1) <= _EVEN_SHARE] if usual else []
        if count in (2, 3) and abs(gap / usual - count) <= _EVEN_SHARE * count and len(even) >= len(near) - 1:
            # Where the attacks lie against the taps on both sides says where they have to be inside.
            inside = [taps[index] + gap * step / count for step in range(1, count)]
            beside = [_beside(tap, starts) for tap in taps[max(0, index - _AROUND) : index + 2 + _AROUND]]
            usually = statistics.median([value for value in beside if value is not None] or [0.0])
            struck = [_beside(tap + usually, starts) for tap in inside]
            if all(value is not None and abs(value) <= _GOES_ON_SECONDS for value in struck):
                filled.extend(inside)
                missed.extend(inside)
        filled.append(float(taps[index + 1]))
    return filled, missed


def _beside(moment: float, starts: Sequence[float]) -> float | None:
    """How far the nearest attack is from a moment, or ``None`` when none is near."""
    place = bisect_left(starts, moment)
    found = min(starts[max(0, place - 1) : place + 1], key=lambda start: abs(start - moment), default=None)
    return None if found is None or abs(found - moment) > _NEAR_SECONDS else found - moment


def _with_untapped(beats: Sequence[float]) -> list[float]:
    """The beats with those a musician left out while they were not tapping."""
    filled = [beats[0]]
    for index in range(1, len(beats)):
        near = beats[max(0, index - 1 - _AROUND) : index + _AROUND + 1]
        usual = statistics.median(b - a for a, b in zip(near, near[1:]))
        gap = beats[index] - beats[index - 1]
        steps = round(gap / usual) if gap > _LONGEST_HELD * usual else 1
        filled.extend(beats[index - 1] + gap * step / steps for step in range(1, steps + 1))
    return filled


def _lateness(taps: np.ndarray, times: np.ndarray, strengths: np.ndarray, whole_bars: bool) -> float:
    """How far behind the music the taps are on the whole: where they, and the first ones of the bars above all, meet the most attacks."""
    marks = np.arange(0.0, max(times[-1], taps[-1]) + 1.0, 0.005)
    attack = np.histogram(times, bins=np.append(marks, marks[-1] + 0.005), weights=strengths)[0]
    spread = np.exp(-0.5 * (np.arange(-20, 21) * 0.005 / 0.025) ** 2)
    attack = np.minimum(np.convolve(attack, spread, mode="same"), 3.0)  # one loud chord is not worth ten taps
    met = lambda some: np.array([np.interp(some - late, marks, attack).mean() for late in _LATENESSES])  # noqa: E731
    every, bars, other = met(taps), met(taps[::4]), max((met(taps[::beats]) for beats in _BARS_OF), key=np.max)
    if other.max() > _NOT_IN_FOUR * bars.max():
        bars = other
    clear = whole_bars and bars.max() > _CLEAR_BARS * every.max()
    spread_out = _LATENESS_SPREAD if clear else _LATENESS_SPREAD_ALONE
    likely = np.exp(-0.5 * ((_LATENESSES - _USUAL_LATENESS) / spread_out) ** 2)
    score = every / (every.max() or 1.0) + (_BARS_COUNT * bars / bars.max() if clear else 0.0)
    return float(_LATENESSES[int(np.argmax(score * likely))])


def _nearest_attacks(taps: Sequence[float], times: np.ndarray, strengths: np.ndarray) -> list[float]:
    placed = []
    for tap in taps:
        first, last = np.searchsorted(times, (tap - _NEAR_SECONDS, tap + _NEAR_SECONDS))
        if first == last:
            placed.append(float(tap))
            continue
        near, strong = times[first:last], strengths[first:last]
        together = (strong[None, :] * np.exp(-(((near[:, None] - near[None, :]) / _TOGETHER_SECONDS) ** 2))).sum(axis=1)
        best = near[int(np.argmax(together * np.exp(-0.5 * ((near - tap) / _LIKELY_SECONDS) ** 2)))]
        same = np.abs(near - best) < _SAME_ATTACK_SECONDS
        placed.append(float((near[same] * strong[same]).sum() / strong[same].sum()) if strong[same].sum() > 0 else float(best))
    return placed


def quarters_from_dotted(beats: Sequence[float]) -> list[float]:
    """Three quarter notes for every two dotted quarters tapped in 6/8 or 12/8."""
    count = int((len(beats) - 1) * 1.5 + 1e-9) + 1
    return [float(value) for value in np.interp(np.arange(count) / 1.5, np.arange(len(beats)), beats)]


def _eighths_tapped(gaps: Sequence[float], eighth: float, bar: int) -> tuple[float, list[int]]:
    """How many eighths each tap stands for in bars of this many that are mostly tapped on their first, and its cost.

    The eighth goes along with a player who speeds up or slows down.
    """
    best = {0: (0.0, eighth)}
    steps: list[dict[int, tuple[int, int]]] = []
    for gap in gaps:
        reached: dict[int, tuple[float, float]] = {}
        step: dict[int, tuple[int, int]] = {}
        for place, (cost, now) in best.items():
            for length in _TAPPED_EIGHTHS:
                total = cost + ((gap / now - length) / 2) ** 2 + (_BAR_NOT_TAPPED if place + length > bar else 0.0)
                after = (place + length) % bar
                if after not in reached or total < reached[after][0]:
                    reached[after] = (total, now + _FOLLOW * (min(max(gap / length, now / 1.1), now * 1.1) - now))
                    step[after] = (place, length)
        best = reached
        steps.append(step)
    place = min(best, key=best.__getitem__)
    cost, lengths = best[place][0], []
    for step in reversed(steps):
        place, length = step[place]
        lengths.append(length)
    return cost, lengths[::-1]


def tapped_eighths(taps: Sequence[float], bar: int, shortest_quarter: float) -> list[float] | None:
    """Every eighth of a song in 7/8 or 5/8 that was tapped unevenly or in eighths, or ``None`` where every tap is a quarter."""
    taps = without_double_taps(taps)
    gaps = [b - a for a, b in zip(taps, taps[1:])]
    usual = statistics.median(gaps)
    even = list(taps) if usual < shortest_quarter else None
    if usual < _ONLY_EIGHTHS or sum(max(a, b) / min(a, b) > _UNEVEN for a, b in zip(gaps, gaps[1:])) < len(gaps) / bar:
        return even
    tried = gaps[:_TAPS_TO_JUDGE]
    eighths = [usual / 4 * 1.04**step for step in range(math.ceil(math.log(6, 1.04)))]
    cost, eighth = min((_eighths_tapped(tried, eighth, bar)[0], eighth) for eighth in eighths)
    if cost > _DOUBTFUL_TAP * len(tried):
        return even
    lengths = _eighths_tapped(gaps, eighth, bar)[1]
    if max(map(lengths.count, _TAPPED_EIGHTHS)) > _MOSTLY_EVEN * len(lengths):
        return even
    places = np.concatenate([[0], np.cumsum(lengths)])
    return [float(time) for time in np.interp(np.arange(places[-1] + 1), places, taps)]


def even_taps(taps: Sequence[float], parts: Sequence[tuple[float, float]]) -> list[float]:
    """Every quarter of a song whose parts in 7/8 or 5/8 may be tapped unevenly, as in two, two and three eighths.

    ``parts`` are the start and the length in quarters of each part that the musician set. Only inside those that end
    in the middle of a quarter can a tap stand for another length than a quarter; the quarters are then counted on from
    there, between the taps where it has to be.
    """
    gaps = [b - a for a, b in zip(taps, taps[1:])]
    usual, lengths = statistics.median(gaps), [1.0] * len(gaps)
    near = usual / 4
    spans = []
    for number, (start, length) in enumerate(parts):
        stop = parts[number + 1][0] if number + 1 < len(parts) else math.inf
        if length % 1:
            spans.append((bisect_left(taps, start - near), min(len(gaps), bisect_left(taps, stop - near)), round(2 * length)))
    plain = [index for index in range(len(gaps)) if not any(first <= index < last for first, last, _bar in spans)]
    for first, last, bar in spans:
        beside = sorted(plain, key=lambda index: max(first - index, index - last))[:_TAPS_BESIDE]
        quarter = statistics.median(gaps[index] for index in beside) if len(beside) >= _AROUND else usual
        if max(gaps[first:last], default=0.0) < _LONGEST_HELD * quarter:
            part = gaps[first:last]
            cost, eighths = _eighths_tapped(part, quarter / 2, bar)
            # Whoever taps every quarter, on through the bars, does so evenly.
            if sum((gap / quarter - 1) ** 2 for gap in part) > cost + _BAR_NOT_TAPPED:
                lengths[first:last] = [length / 2 for length in eighths]
    places = np.concatenate([[0.0], np.cumsum(lengths)])
    if all(length == 1 for length in lengths):
        return list(taps)
    return [float(time) for time in np.interp(np.arange(math.floor(places[-1]) + 1), places, taps)]


__all__ = ["even_taps", "place_taps", "quarters_from_dotted", "tapped_eighths", "with_missed_taps", "without_double_taps"]
