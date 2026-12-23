"""Beats a musician tapped along with the recording, placed on the notes they were meant for.

Where a player stretches time freely, a beat tracker follows the wrong pulse or
loses it. A musician does not: they tap every beat, starting on beat 1 of a bar,
and the bars follow the taps. A hand is some 20 to 50 ms late and uneven, so and
wireless headphones add more, so the whole is moved back first and then each tap
goes to the attack it was meant for. Every tap counts as one beat, however long
the player waited on a note; only where nobody tapped for longer than a held
note lasts are the beats in between filled in.
"""

from __future__ import annotations

from collections.abc import Sequence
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
    beats = _with_untapped(without_double_taps(taps))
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


__all__ = ["place_taps", "quarters_from_dotted", "without_double_taps"]
