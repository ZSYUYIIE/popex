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
_USUAL_LATENESS, _LATENESS_SPREAD = 0.03, 0.12


def without_double_taps(taps: Sequence[float]) -> list[float]:
    """The taps without those that bounced."""
    kept = [float(taps[0])]
    for index in range(1, len(taps)):
        near = taps[max(0, index - _AROUND) : index + _AROUND + 1]
        usual = statistics.median(b - a for a, b in zip(near, near[1:]))
        if taps[index] - kept[-1] >= _DOUBLE_SHARE * usual:
            kept.append(float(taps[index]))
    return kept


def place_taps(taps: Sequence[float], attacks: Sequence[tuple[float, float]]) -> list[float]:
    """Move each tap to the attack it was meant for. ``attacks`` are ``(seconds, strength)``.

    The likeliest attack is near the tap and struck by many or strong notes at
    once. How late the taps are on the whole is found first and allowed for.
    """
    beats = _with_untapped(with_missed_taps(without_double_taps(taps), attacks)[0])
    if not attacks:
        return beats
    times, strengths = (np.array(column, dtype=float) for column in zip(*sorted(attacks)))
    late = _lateness(np.array(beats), times, strengths)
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


def _lateness(taps: np.ndarray, times: np.ndarray, strengths: np.ndarray) -> float:
    """How far behind the music the taps are on the whole: where they meet the most attacks."""
    marks = np.arange(0.0, max(times[-1], taps[-1]) + 1.0, 0.005)
    attack = np.histogram(times, bins=np.append(marks, marks[-1] + 0.005), weights=strengths)[0]
    spread = np.exp(-0.5 * (np.arange(-20, 21) * 0.005 / 0.025) ** 2)
    attack = np.minimum(np.convolve(attack, spread, mode="same"), 3.0)  # one loud chord is not worth ten taps
    met = [np.interp(taps - late, marks, attack).mean() for late in _LATENESSES]
    likely = np.exp(-0.5 * ((_LATENESSES - _USUAL_LATENESS) / _LATENESS_SPREAD) ** 2)
    return float(_LATENESSES[int(np.argmax(np.array(met) * likely))])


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


__all__ = ["place_taps", "quarters_from_dotted", "with_missed_taps", "without_double_taps"]
